---
name: hem-parallel-release
description: SOP for taking feature work to cloud dev fast by running every stage in parallel chunks - split, parallel reviews, parallel test-first fixes, parallel local CI, parallel GitHub CI PRs, merge each on green, auto deploy dev. Use when asked to deploy a feature branch, ship, release, fix CI, "continue until deployment", or "go faster / more agents / parallel".
---

# Parallel release SOP

Owner words: "always deploy maximum amount of agents, do parallelism ... take chunks of the code and do parallel
reviews, parallel testing, parallel development, parallel CIs on local, and parallel CIs on GitHub ... we need it
to be faster." Runs with no owner approval until a stop-list item (end of this file).

## Where it runs
- the build server is the engine: manager session in tmux `master`, builders as its subagents, 4 GitHub runners
  (actions-runner, -2, -3, -4). Mac sessions only relay and watch.
- Capacity rule: as many agents as there are disjoint chunks, while the build server load average stays under 18
  (`uptime`). Over it, queue; never kill a running agent. One writer per file.

## The loop (every stage fans out, nothing waits on an unrelated chunk)

1. **Split.** `git diff --stat origin/dev...<branch>` and group files into chunks that do not share files:
   by area (`apps/server/<module>`, `apps/web/<surface>`, `packages/*`, `e2e/<area>`, migrations alone, docs alone).
   Target 300 to 400 lines a chunk. Migrations, money, stock, permissions each get their own chunk.
2. **Parallel reviews**, one agent per chunk per review type, all at once:
   built-in `code-review`, `security-review`, `code-review-skill` (stack checklist); `pstack:thermos`, added for
   chunks that touch money, stock or permissions. (`mattpocock-skills:code-review` only with the owner watching.)
   Each returns findings as a list with file:line; no edits. Each review agent gets the CI-RISK focus block of hem-fable-chain section 4.
3. **Parallel fixes**, one fixer per chunk, test-first (`mattpocock-skills:tdd`): red test, fix, green, mutation
   check. Fixers own only their chunk's files.
4. **Parallel local CI** on the build server, per chunk: typecheck + lint once for the tree, then vitest per area
   (`--maxWorkers=4`) and e2e per area, side by side. Full vitest run once before any "ready".
   **Local gate**: no ready line and no push until hem-github-ci section A steps A0 to A9 hold on the SAME merged sha (FULL vitest by `pnpm preflight`, FULL e2e by `pnpm ci:replay --job e2e-shard`, CAD reported only; the e2e tier by the diff comes with `pnpm gate:pr`; until then run FULL e2e) and the ready line carries the 8-line LOCAL PROOF block. The manager runs the A10 checks itself and refuses without them. The ready line carries the counts (vitest pass/fail, e2e pass/fail). GitHub CI is the
   confirmation, never the place reds are found.
5. **Parallel GitHub CI.** One branch and one PR into dev per green chunk, pushed with at most 2 CI runs live at once; the next PR is pushed when a live run ends. A fix commit for a PR whose run is still green waits for that run (push word is off).
   PRs go through bash scripts/ci/box-guard.sh --for push --wait; manual step = count the runs with the hem-github-ci A1 commands.
   Each PR uses the e2e shards. CAD/3D e2e (e2e/cad) runs in its own non-blocking job (quarantine).
6. **Watch all PRs at once.** Green PR: merge (`gh pr merge --merge`) at once, merge only green.
   Red PR: save failed job logs (`gh run view --job <id> --log-failed`), hand them to that chunk's fixer, back to
   step 3 for that chunk only. Other chunks keep moving.
   Before `gh pr merge`: hem-github-ci A1 again (disk hard stop, load queue), so the dev push run starts on a quiet box (L30). Load 18 is report-only in its first week.
7. **Dev CI and deploy.** After merges, the dev push run must be green; the the cloud deploy watcher (`deploy-cli watch dev`, every
   2 min, window open) deploys it. A feature branch may be deployed by hand to cloud dev without asking
   `deploy-branch.sh <branch>` then `deploy-cli hold dev` until its PR is merged.
8. **Verify live**: `/opt/product/dev/last-sha` equals the sha, https://dev.example.com returns 200,
   login route 401 for a fake user, containers healthy. Then report.

## Skills at each stage, code to deploy
Each stage loads its skill; an agent at that stage names the skill in its report. The reviews of step 2 stay as they are.

| Stage | Skill | Use |
|---|---|---|
| Impact map (hem-fable-chain 1b) | `pstack:blast-radius` | callers, tests and surfaces the diff can break; feeds the IMPACT MAP block |
| Pre-push diff review | `review` (gstack) | one extra pass on the merged diff, beside step 2; findings go to the chunk fixer |
| Merge conflict | `pstack:fix-merge-conflicts` | every rebase or merge with conflicts; then hem-github-ci A again |
| PR body | `mattpocock-skills:pr` + `pstack:make-pr-easy-to-review` | body under the IMPACT MAP + LOCAL PROOF + TDD blocks; split noisy commits |
| Merge order | `merge-queue`, `landing-report` (read only) | rank open PRs by what lands first; the order ends one-PR jams (one hold once stopped 16 branches for 17 h) |
| Watch a live PR | `pstack:babysit`, `pstack:get-pr-comments` | watch CI and review comments until green; never merge red |
| Red GitHub CI | `pstack:fix-ci` + hem-github-ci C (retro) | read the failed job, fix test-first, lessons row |
| Close the branch | `superpowers:finishing-a-development-branch`, `superpowers:verification-before-completion` | proof that the claim holds before "done" |
| After deploy on dev | `canary` | watch the dev site for errors and slow pages for 10 min after each deploy; a red = rollback word to the owner |
| Docs after release | `document-release` | What's New and docs match what shipped |
| Weekly | `ci-audit` | CI speed and critical path; the slow e2e tier is the bottleneck |

Not used, and why: `gstack-ship` (pushes on its own tests; our push needs hem-github-ci A on the build server first). `/ship` and `/steward` are typed by the owner only: the owner may type /steward on a PR to have a session watch it.

## State for the dashboard
Every stage change writes one line per chunk to `__OPS_DIR__/scratch/release/pipeline-state.json`
(item, chunk, branch, sha, node, state, since, links) so the Dev Desk deployment graph shows where each chunk is.

## Stop list (the only reasons to pause and ask the owner)
Business rules for money, stock, permissions or approvals; a migration that destroys or rewrites data; anything on
main or prod (on hold); a secret in a diff; a new paid service. Everything else runs.

## Never
Merge red; hold a green chunk for a red one; one agent doing chunks in a row; edit a test only to make it pass;
force-push; push to main.
