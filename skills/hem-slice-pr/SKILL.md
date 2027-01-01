---
name: hem-slice-pr
description: Cut a big agent-built change into stacked PRs that end on the one PR the owner must read (the one-way door), then turn review findings into ratcheted checks. Use whenever a branch or PR is large (roughly 400+ changed lines or 10+ files), before opening any PR that mixes UI with migrations, money, stock, permissions, approvals or outside services, when the owner says "slice", "stack", "split this PR", "stacked PRs", "one-way door", "ratchet", or when a reviewer leaves the same kind of comment twice.
---

# hem-slice-pr: stacked PRs that end on the one-way door

Default PR shape for large changes. Source: a public 22,505-line PR, cut into nine stacked PRs where only one (four lines of SQL) needed a full human read.

Why this exists: the owner will not read thousands of agent-written lines, and green tests were written by the same agent. So the review that matters is the part that cannot be taken back. Your job is to make that part small, last, and impossible to miss, and to make every other part safe to revert.

## 1. Sort every change by door

- **Two-way door**: merge, and if wrong, revert and you are back where you were. UI, pure logic behind no entry point, tests, docs, glossary, What's New.
- **One-way door**: hard or impossible to take back once merged and run. In this repo:
  - any migration or seed that touches real data (`pnpm db:migrate` on the shared DB; the journal `when` can never move after apply);
  - money, stock, approval, permission or tenant guards (CLAUDE.md §3 "Guards authoritative");
  - outside services: the cloud, mail, GitHub secrets, public ports, tunnels;
  - anything that opens a security hole (auth, sign-in, file upload, public routes).

Write the sort down as a table before cutting: file or hunk, door, why.

## 2. Shrink the one-way door

Before stacking, make the one-way part as small as it can honestly be:
- Fold several migrations from one feature into one. Prefer add-only (new columns, new tables). Dropping or rewriting data is a separate owner decision (CLAUDE.md §9: flag destructive first).
- Keep guard changes to the guard and its test; move the UI around it into two-way PRs.
- If two one-way doors remain, they become two separate PRs, each last in its own stack or in order at the end.

## 3. Cut the stack

Order: two-way PRs first, each building on the one before, ending on the one-way PR. Each PR must:
- review on its own (a reader needs no other PR open);
- pass CI on its own head (the build server preflight = hem-github-ci A3, then prepush), for EACH PR of the stack, bottom first; a red in the base is fixed in the base and the stack rebased, never fixed per PR (L17);
- say in the first line of its description: `Door: two-way` or `Door: one-way`, plus how to undo it;
- give its changed-line count (hand-written lines; say separately how many are generated, e.g. drizzle snapshots).

The stack as a whole:
- Push the stack one PR at a time, bottom first; the next PR is pushed when the one under it is green. Before the first push: hem-github-ci A1 (push only when box-guard.sh says OPEN (it needs 22G free); manual step = `df -BG --output=avail / | tail -1` shows 22G or more). Each ready line carries the LOCAL PROOF block (hem-github-ci A9).
- A stack is gated bottom-up: the base PR has a pr-gate stamp before the PR above it is opened (L17). The stamp comes from pnpm gate:pr; manual step = the green LOCAL PROOF block of the base PR.

Typical order: (1) glossary, ADR or decision note; (2) types and pure logic; (3) service and guard tests; (4) API; (5) UI, unreachable; (6) the one-way PR; (7) the switch-on PR.

Put the one-way PR as late as dependencies allow, and say why when it can't be last. In this repo, code that reads new columns cannot merge before its migration (schema ahead of the DB makes every page 500). So either write the earlier PRs so they don't need the new columns yet (pure logic, unreachable UI against types only), or put the add-only migration before the code that reads it and state that in the plan. Never mix a one-way change into a two-way PR to dodge the ordering. The switch-on PR always comes after every one-way PR.

## 4. Ship it switched off

The repo has no feature-flag library, and the no-hardcoding law forbids an ad-hoc `if (false)`. Use the repo's own switch: earlier PRs add code nothing reaches yet; the last PR adds the entry point (menu item, button, route, pack field placement, or Settings toggle). Its description says how to switch off: revert that PR. If the feature already has a config setting, the switch is that setting and its default.

## 5. Owner-only merge on the one-way PR

The one-way PR's description says, in words: "Owner reads and merges this PR. Agents must not merge it." Agents never merge it, even after CI is green. Commit and push still happen only on the owner's word, each time (CLAUDE.md §9; GitHub Free: no drafts, so use the `unreviewed` label).

## 6. Review the rest for patterns, then ratchet

In the two-way PRs, look for repeated patterns rather than single lines: `as` casts, raw `fetch`, comments hiding a workaround, px instead of tokens, bespoke key handlers. For each pattern seen twice:
- fix it in this PR, and
- add a **ratchet**: a gate that fails on new cases while an allow list holds the existing ones. The list can only shrink. Follow the existing gate scripts (`scripts/*-gate.mjs`, wired in `package.json` as `gate:*` and in preflight). The gate's error names the fix.

Fixing the line fixes one PR; the ratchet fixes every PR after it.

## 7. Retro, and turn findings into checks

At the end of the round the owner runs `/mattpocock-skills:retro` (model invocation is disabled; list it as the last owner row). Ask that it also read the review comments left on these PRs. If a finding says the agent copied a bad pattern from our own docs or standards, fix the docs first, then add the ratchet. A finding counts as fixed only when a check can fail on it.

## Output: the slice plan

Before cutting any branch, post this and continue (the plan is not a question):

| # | PR | Door | Lines (hand / generated) | Contents | Undo |
|---|---|---|---|---|---|

Then: the one-way PR's exact diff summary (tables, columns, guards) and the ratchets to add. Then cut the branches, each off the previous one, and run CI per branch.
