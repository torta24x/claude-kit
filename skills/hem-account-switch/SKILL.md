---
name: hem-account-switch
description: >
  Usage-limit process in 5 steps: detect a Claude stop, tell the owner, save the state, change the
  account only on the owner's word or click, resume the SAME sessions. Use when a session, pane or
  agent result shows a usage limit, a sign-in expiry or a rate limit, or the owner asks for the
  limit process. Build-server commands are tested; Mac steps are not run yet.
---

# hem-account-switch

## When to use (3 cases)
- A pane, a sub-agent result or a workflow result shows a stop line (usage limit, expiry, 429).
- The usage figures show 100% for the 5 h or the 7 d window.
- The owner asks to see, save, switch or resume a limit stop.

## The 5 steps (overview)

```mermaid
flowchart LR
  A[1 Detect] --> B[2 Tell owner]
  B --> C[3 Save state]
  C --> D{Owner word or click?}
  D -->|no| W[Wait for reset]
  W --> E[5 Resume same sessions]
  D -->|yes| S[4 Switch account]
  S --> K[Confirm: list, auth, desk live, usage]
  K --> E
  E --> J{Running?}
  J -->|yes| Z[Close: blocker cleared]
  J -->|no| B
```

- CLI: `node ~/.claude/skills/hem-account-switch/bin/limit.mjs <command>`.
  - Below, `limit` means that full command.
  - Exit 0 = ok. Exit 3 = refused; it prints `{ error, fix }`. Exit 1 = error.
- Register: one JSON file for each stop in `~/.claude/limit-stops/` (mode 600).
  - Each file holds sessions, tickets, reset time, usage figures, gate and log.
  - It holds a slot NAME only. It never holds an email, a token or a sign-in file.
- The same leaf code runs in the skill and in Dev Desk.
  - Desk: `src/limit-detect.mjs`, `src/limit-process.mjs`.
  - Skill: `bin/limit-detect.mjs`, `bin/limit-process.mjs` (byte copies; the lead copies them).

## Step 1: Detect

Three sources (use the one that has the stop):
- Panes: `limit check` reads each cc-run tmux session (the ones with `@cc_dir`).
  - It reads the last 15 non-blank lines of the active pane. Read-only.
- Agent result: the stop is in a sub-agent or workflow result, not on a pane.
  - Save the result text to a file in the scratchpad, then:
    `limit check --text-file <path> --session <lead session name>`
  - Or send it on stdin: `limit check --text - --session <name>`.
  - This is the usual case for a model limit: the agents stop, the lead pane runs on.
- Usage figures: `limit check` also reads `GET /api/system/usage` on the local desk.
  - 100% on the 5 h or 7 d window counts as a stop, also with no stop line.
- Kinds: usage-limit, expiry, rate-limit, other, warning, none.
  - A model limit (for example `You've hit your Fable limit`) has scope `model:Fable`.
  - Talk about limits in a pane is "weak": it is never a stop.
  - A warning ("Approaching usage limit") is never told (default F3a).
- Add `--json` for the full answer.

## Step 2: Tell

Run step 3 first: `tell` needs the saved record.
- Build server and Mac: `limit tell --stop <id>`.
  - It prints the owner message once: lead line, one row, options table, steps table.
  - Put it in the reply as it is, in the owner's table format.
- What the owner sees:
  - Session, the exact stop line, the reset time, 5 h % and 7 d %.
  - Options: A wait for reset (star, the default); B change model (model limit only);
    C change account.
- When the whole account is at its limit, no Claude session can write in chat.
  - Then the channel is the ticket blocker and the Dev Desk Limits card.
  - `limit watch` (cron, no LLM) writes both. The chat row goes out in the next turn that runs.

## Step 3: Save

- Build server and Mac: `limit save` (panes and usage), or with the agent-result source:
  `limit save --text-file <path> --session <name>`.
- Order: register file first, then tickets, then the message file. A failed ticket write is
  logged in the record and does not stop the others.
- Tickets touched: each ticket in building, testing or review whose branch is the branch of
  the session folder. It gets `fields.limitStop` (pointer) and `fields.blocker`.
- One open record for each stop key. A second `save` or `watch` of the same stop adds no record.
- Sessions touched: none. Save reads panes; it types nothing.

## Step 4: Switch (owner word or owner click only)

Default (G1 open, fail-closed): the skill door CANNOT switch.
- `limit switch ...` answers exit 3 `desk_only`, fix
  `Owner: open Dev Desk, Machines, Limits, Switch`. It runs no cc-account command.
- The owner switches on Dev Desk: Machines tab, Limits card, pick the slot, press Switch.
  - That route answers only on the public listener to the signed-in owner (own page only).

### Build server, skill door (only when POLICY.skillSwitch is true)
1. `limit tell --stop <id>` issues a new 6-character code and prints it once.
   - The code is in no file this skill writes (the session transcript can hold it).
     The record keeps its hash only. Valid 12 h, single use.
2. The owner types in chat: `switch account <slot> <code>`.
3. The lead relays it verbatim:
   `limit switch --stop <id> --to <slot> --owner-word "switch account <slot> <code>"`
   `--relayed-by <session>`
4. The CLI then does these checks and steps, in this order:
   - `cc-account list`: the slot exists and is not the current slot.
   - Gate: word form, code, not used, not expired, watchdog rotate off.
   - Desk pre-check: `GET /api/accounts/live` says verified and slot = current.
     Else it stops (`current_mismatch` or `desk_down`): switch on Dev Desk instead.
   - `cc-account save <current>`, then the cc-account switch to the new slot. Nothing else.

### Confirm (both doors)
- `cc-account list` shows `* <slot>`.
- `claude auth status`: the CLI prints signed-in yes or no and the plan word only.
- `GET /api/accounts/live`: verified and slot = the new slot.
- After 60 s: the usage row of this machine has numbers and no note `sign-in expired`.
- The result goes into `record.switch` (verified true only when list and live agree).

### Mac
- No cc-account on the Mac. The skill does not add one.
- The owner signs in himself: `/login` in the Claude panel or terminal, or `claude auth login`.
  - His own sign-in in the browser is the gate on the Mac.
- Confirm: `claude auth status` (signed-in yes or no and the plan word only).
- The VS Code profile picks the account for each repo. The skill edits no profile.
- Not run on a Mac yet. First Mac run: with the owner, as a dry run.

### Sessions touched by a switch
- Every tmux Claude session of the record. A running Claude keeps the old sign-in until it
  restarts. So step 5 always follows a switch.

## Step 5: Resume the SAME sessions

- Only after a switch, or after the reset time (then Claude gets a plain `continue`).
- See first: `limit resume --stop <id> --dry-run` (types nothing, writes nothing).
- Then: `limit resume --stop <id>`.
  - Claude still open after a switch: the desk restarter restarts it with
    `claude --resume <id>` (from `deskSrc` in config.json). Busy panes are skipped.
  - Claude has exited: one fixed line (`claude --resume <uuid>` or `claude --continue`).
    - Typed only when the pane is not dead and not in copy mode (`0|0`).
  - No pane (agent result): manual. Send SendMessage to the SAME agent ids;
    workflows use resumeFromRunId. Never a fresh agent.
- Check after 20 s and 60 s: running, still_stopped, or manual (look at the pane).
- Report table: Session | Pane | Ticket | Result | Why.
  - Running sessions: ticket blocker cleared, `limitStop.state` = resumed.
- Mac: reopen the same session (`claude --continue` in the same folder, or the panel history).

## Other commands (read-only)
- `limit status [--json]`: each stop record, its state and its next step.
- `limit watch`: the cron pass. It detects, saves, writes ticket blockers and the message file.
  It calls cc-account `list` only. Not in the crontab yet (switch-on step 2).
- `limit doctor`: rotate off or on, cc-account, desk, register folder mode, kit copy, leaf,
  restarter, `skill switch: off|on`, `loopback owner header: open`, and
  `watchdog sees the real limit line: yes`.

## The gate, said plainly
- The skill door is a process rule and an audit trail. It is NOT a lock.
  - Any shell on the build server can run cc-account directly.
  - Any local process can call the old desk accounts routes as an owner (loopback header).
  - Test seams: LIMIT_LEAF_DIR (other leaf code, so another POLICY) and LIMIT_NOW (the clock
    of the 12 h code). Any shell can set them.
  - This build adds no new way to switch. It does not close these three paths.
- On the skill door the word proves intent for ONE stop (code, single use, 12 h).
  It does not prove who typed it: an agent relays it.
- Only the desk door proves identity (the signed-in owner on the public listener).
- Do not say "cannot be bypassed" in a handoff until the loopback ticket KIT-LOOPBACK ships.

## Never do (7 rules)
- Never switch, sign in or restart without the owner's word or click.
- Never turn on watchdog rotate (`CC_WATCHDOG_ROTATE`). Never use the rotate verb of cc-account.
- Never read, print, copy, log or move a sign-in file, a slot file, a token or a keychain item.
- Never put the code in a file, a ticket or a log.
- Never send a write request to the live desk from a test.
- Never type into a pane in copy mode.
- Never start a fresh agent to replace a stopped one: resume the same one.

## Defaults (each one is one constant)
| Fork | Default | Change it here |
|---|---|---|
| F1a | the process ticket links the earlier one | ticket text only |
| F2a | skill first, Dev Desk view second | build order only |
| F3a | tell at the hit only, no early warning | `POLICY.warnPct` in limit-process.mjs |
| G1 | skill door cannot switch (fail-closed) | `POLICY.skillSwitch` in limit-process.mjs |
| G2 | model limit: tell options wait / model / account | `ownerMessage` options |
- G1 is open with the owner: "Skill may switch on your typed word + code (a), or Dev Desk only (b)".
- Change a constant in the desk file, then the lead copies both leaf files into `bin/`.

## Switch-on (lead steps, later, not this build)
1. Merge and deploy the desk with `limits.on` false.
2. Add the cron line (or run one `limit save`), so a stop record exists:
   `*/5 * * * * node $HOME/.claude/skills/hem-account-switch/bin/limit.mjs watch >/dev/null 2>&1`
3. Set `limits.on` true in the live desk config.
   - With no record the Switch button stays disabled.
4. Add the usage-limit line to CLAUDE.md on both machines (owner's file: show it first).
5. Run `bash ~/code/claude-kit/sync.sh` on the build server, then on the Mac.

## Settings
- `config.json`: `dir`, `deskUrl` (loopback only), `deskUser`, `deskSrc`, `kitDir`,
  `watchdogBin`, `machine`, `usageMachine`, `usageWaitMs`, `resumeWaitsMs`, `loopbackTicket`.
- Test seams (env; LIMIT_NOW and LIMIT_LEAF_DIR are bypass paths, see The gate):
  LIMIT_TMUX_BIN, CC_ACCOUNT_BIN, LIMIT_CLAUDE_BIN, LIMIT_CRONTAB_CMD,
  DESK_URL, DESK_USER, LIMIT_DIR, LIMIT_DESK_SRC, LIMIT_NOW, LIMIT_LEAF_DIR, LIMIT_MACHINE,
  LIMIT_USAGE_WAIT_MS, LIMIT_RESUME_WAITS_MS, LIMIT_KIT_DIR, LIMIT_WATCHDOG_BIN.
- Tests: `tests/` (ACC-T1..T10). Run them with load under 18 only.
