# claude-kit

Standards for Claude Code in one repository: skills, guard hooks, page templates and rules.
Every machine and every repo pulls from this one source. Text follows ASD-STE100.

## Big picture (1 flow)
```mermaid
flowchart LR
  A[claude-kit main] -->|kit-sync, hourly| B[~/.claude on each machine]
  A -->|kit-sync, hourly| C[repos in repos.txt]
  D[overlay.env on the machine] -->|fills __NAME__ tokens| B
  A -->|tools/public-scan| E[public-safety gate before push]
```

## Contents (13 paths)
| Path | What it holds |
|---|---|
| global/ | Rule files. `CLAUDE.template.md` is a starter for your own `~/.claude/CLAUDE.md` |
| skills/ | Skills (hem-*): fable-chain, github-ci, parallel-release, slice-pr, portfolio, switch |
| hooks/ | Guard hooks and their tests (git-guard, agent-chain-guard, careful-scratch, others) |
| agents/ | Agent role files and an import script |
| artifact-page/ | `template.html`: start every page here |
| grill-page/ | Question page with sample cards |
| grid/, motion/ | Shared background grid and motion snippets |
| repo-starter/ | `CLAUDE.md` for a new repo, with fill-ins |
| bin/kit-sync.sh | Hourly pull of the kit into machines and repos |
| tools/ | `public-scan`, `render-placeholders`, pre-push hook, their tests |
| install.sh, sync.sh | One-off install; `sync.sh` is retired as the source |
| tests/ | Install, sync and kit-sync tests |
| docs/ | Before and after pictures for each publish |

## Source and sync (kit-sync)
The source of the kit is the main branch of this repository.
`sync.sh` (machine to kit) is retired as the source. Do not use it to publish a change.
To change a skill or a hook: edit it in a clone of this repository, then push to main.
`bin/kit-sync.sh` runs each hour at minute 23 on each machine.
It copies the kit skills and hooks into `~/.claude`, and the kit skills into each repository in
`~/.config/kit-sync/repos.txt`.
It does not replace a file that you changed on the machine. It keeps the file and prints
`CONFLICT <path>`.
Install on a machine: `bash bin/kit-sync.sh --install`.
State: `~/.local/state/kit-sync/manifest.tsv` and `log`.

## Use (3 tasks)
### Start a new repo
1. Run `bash install.sh repo <path>`.
2. Fill the `__PLACEHOLDERS__` in `<path>/CLAUDE.md`.
3. Start each page from `docs/artifact-page/template.html`.

### Set up a machine
1. Write `~/.config/kit-sync/overlay.env` (see `PLACEHOLDERS.md`).
2. Run `bash install.sh machine`. It renders each `__NAME__` token from `overlay.env`.
   A file with a missing key is not installed. The install prints `HOLD <file>: missing key <KEY>`.
3. The install seeds `~/.claude/CLAUDE.md` from `global/CLAUDE.template.md` only when it does not exist.
   The kit never overwrites your `~/.claude/CLAUDE.md`. Keep private rules there.
4. Merge this block into the `hooks` key of `~/.claude/settings.json`:

```json
{
  "hooks": {
    "PreToolUse": [
      {"matcher": "Bash", "hooks": [
        {"type": "command", "command": "python3 ~/.claude/hooks/git-guard.py"},
        {"type": "command", "command": "python3 ~/.claude/hooks/careful-scratch.py"}
      ]},
      {"matcher": "Agent", "hooks": [
        {"type": "command", "command": "python3 ~/.claude/hooks/agent-chain-guard.py"}
      ]}
    ],
    "Stop": [
      {"hooks": [
        {"type": "command", "command": "bash ~/.claude/hooks/mutant-check.sh"}
      ]}
    ]
  }
}
```

- `gstack-off.py` and `migrate-chain-ledger.py` are commands you run by hand. They are not hooks.

### Keep private values private
1. Write your private values in `~/.config/kit-sync/overlay.env` (see `PLACEHOLDERS.md`).
2. kit-sync renders each `__NAME__` token from that file before a file lands in `~/.claude`.

## Setup tools (6)
- `hooks/reply-check.py`: Stop hook; blocks pointer words, a blocker with no fix, tags in tables.
- `hooks/desk-sync.py`: Stop hook; sends each owner prompt (marked block) and task tables to the server.
- `bin/hooks-wire.py`: adds or removes one hook group in `settings.json`, with a backup.
- `artifact-page/page-lint.mjs`: checks a question page before publish. Exit 0 = clean.
- `bin/relay`, `bin/rules-insert.py`, `bin/rules-diet.py`: relay, rules section, rules diet with undo.
- `bin/msg-share.py`: share of session messages sent by SendMessage in the last 24 h. Read-only.

## The scan
- `tools/public-scan` checks a tree, a commit and its history, or all refs.
  It finds addresses, e-mails, home paths, links, ticket ids, secrets, pictures and private words.
- Private words live in `~/.config/oss-private-words.txt`, one regex per line. Never commit it.
- Exit 0 is clean. Exit 1 is a hit. Exit 2 means the scan could not run, so the push stops.
- Run `bash tools/setup-hooks.sh` once in each clone. The pre-push hook then runs the scan.
- The scan prints the kind and the place of a hit. It never prints the matched text.

## Related repositories
- [dev-ai-desk](https://github.com/torta24x/dev-ai-desk): the task desk.
- [atlas](https://github.com/torta24x/atlas): the team structure and loop.

## Licence
MIT. See `LICENSE`.
