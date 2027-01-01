---
name: hem-github-ci
description: SOP for changing, reviewing and pushing anything that runs in the product repo's GitHub CI (workflow files, test setup, e2e fixtures, gates) and for the retro that MUST follow every failed GitHub CI run. Holds the living lessons table and the pre-push checklist. Use before any push that will run CI, before editing .github/workflows or shared test setup, whenever a GitHub CI run fails or is cancelled, and when asked "why is CI red / slow".
---

# GitHub CI SOP

Rule of the owner: after every failed CI pipeline, run a retro, find the cause, and update this skill with the
new rule, so the way to change, review and push CI work stays on one SOP. Works with `hem-parallel-release`
(stages) and its local gate step.

Placeholders (see PLACEHOLDERS.md): __OPS_DIR__ the private ops folder, __BUILD_HOST__ the build server,
__LAPTOP_HOST__ the laptop, __PRODUCT_REPO__ the main product repo. Limits below (22G, load 18, 2 runs, 6 slots,
16G) are the defaults of one team: set your own, keep the shape.

Before the first line of code and before each merge: read `ci-traps.md` beside this file (top causes of red runs, the check that catches each one in minutes) and run the guard set it names.

## A. Before any push that runs CI (on the build server, same sha). Each step writes one line of the LOCAL PROOF block. No line = not run = no ready line.
A0. Base first. Fetch the remote, merge its dev branch, commit, then run every step below on that merged commit. `git status --porcelain` shows no tracked change and no untracked source file. Read the base: `gh run list --branch dev --workflow ci --limit 1 --json conclusion,headSha`. Base red: write its red test ids in the proof block as INHERITED and do not fix them in this branch.
  After each merge of dev (A0, A8): date-ordered data files (release notes, what's-new lists) keep their entries in date order; a doc that cites a file or line that dev moved gets its citation re-read, then the doc-parity stamp is redone in its own commit.
A1. Box. Two rules, not one.
  Disk = hard stop, one number (22G): push only when the box guard script says OPEN (it needs 22G free); with no guard script: `df -BG --output=avail / | tail -1` shows 22G or more. Not OPEN: write a blocker row "prune the build cache"; a nightly job may prune build cache older than 48 h (cache only). Under 22G: no push, no re-run, no merge, no exception; the CI guard fails every shard under 20G.
  Load = queue, not skip. `uptime` load5 under 18 AND the count of live plus queued CI runs (`gh run list --workflow ci --status in_progress --json databaseId -q length`, same with `--status queued`) is 0 or 1 (2 CI runs at once, then a push waits): go. Else wait: `timeout 7200 bash -c 'until [ "$(cut -d" " -f2 /proc/loadavg | cut -d. -f1)" -lt 18 ]; do sleep 600; done'` (exit 124 = the 2 h ran out). After 2 h: push only when 0 CI runs are live or queued, write `load5 <x> after 2 h wait` in the A1 line; else blocker row. Heavy slots: at most 6 heavy local runs (A3, A5, a docker build) at once; at most 2 while a CI job runs on the box.
  Optional report-only period: while a new load limit is being introduced, write load5 <x> REPORT-ONLY in the A1 line and go; do not hold a push for load. Disk and the 2-run count still hold.
  Memory = cap. Every full local proof starts through a cap wrapper (for example __OPS_DIR__/box-cap/heavy.sh -- <cmd>); a standalone preflight or ci:replay does too (for ci:replay add --env NODE_OPTIONS=--max-old-space-size=4096). Host stages (A3, A5) run under a watchdog that checks every 1 s and kills the run's whole process tree when it holds over 16G, and writes a KILL line; it is not a kernel guarantee. A kernel cap (cgroup scope) needs a sudo scope. Each docker run of a stage gets --memory=16g from a docker shim first on PATH. A stage that ends with exit 137 = memory kill, not a test red: read the minute memory log and the watchdog log first, before any re-run. Raise the cap only by env on the next run, with the watchdog PEAK line in the note.
  Never edit a script while a run uses it: write a new file, switch on the next run.
  Stops: start a detached heavy run as `bash <heavy wrapper> -- bash <marker wrapper> -- <cmd> >> <log> 2>&1`. Stop it only with a stop script that takes a reason and a pid (`--why "<reason>" <pid>`); a plain kill of the leader pid does nothing and leaves no record. Exit 143: read the STOP lines in the stops log first. Never pick a pid by pgrep -f or any pattern: an agent hits its own shell that way.
  Do A1 again right before the push, before each re-run and before each merge.
A2. Impact map. The PR body carries the filled IMPACT MAP (hem-fable-chain section 1b), re-run on the final diff. No planner: the pusher fills it; a fix push uses the short form.
A3. Honest gate. On the build server: `mkdir -p __OPS_DIR__/scratch/preflight && pnpm preflight --ref <branch> 2>&1 | tee __OPS_DIR__/scratch/preflight/<sha8>-a3.log` (clean worktree of the commit, every ci.yml gate, own ephemeral database, tests in the CI container; it prints `commit <sha8> (--ref ...)`). The tee'd log IS the evidence. From the laptop only: `pnpm preflight:remote --ref <branch>` (it reaches the build server by ssh alias __BUILD_HOST__). A quick pre-push check is the 3 minute check, NOT this step. The unit-test gate takes a host lock: it waits behind any unit-test run on the box and CI test shards wait behind it, so do not start it while a CI test shard is live (A1).
A4. Git-state tests, after EVERY merge of dev, also when A3 ran before that merge. ONE container call, all files in it (one lock take): the repo's doc-citation, doc-parity, frame-coverage, test-id and release-notes tests, plus each new or changed unit-test file that needs no database. Add the UI law files when the impact map has hits. A test that needs a database is not run here: it runs in A3. Time: about 3 min alone; up to 40 min behind the lock.
A4b. Impact rows closed on HEAD: `pnpm gate:pr` prints IMPACT CLOSED. Without that gate: do A2 by hand on the final diff and write A4b manual in the A2 proof line.
A5. E2E on the merged commit: FULL e2e, every shard's specs; slow graphics-heavy specs may be reported only. `pnpm gate:pr` may pick the e2e tier by the diff (docs, normal, full); without it: FULL, the command below. Command, never on the shared dev database: `pnpm ci:replay --sha <branch> --job e2e-shard 2>&1 | tee __OPS_DIR__/scratch/preflight/<sha8>-a5.log`. It replays the e2e shard jobs of ci.yml one after another on a clean clone with its own env prefix and database. It refuses while a GitHub job runs on this box, and its disk guard step fails under 20G. A plain `playwright test` on the host under one time cap is NOT this step: the full suite does not fit it. A hand run of a few specs (A6) with `CI=1 pnpm e2e:scored <paths>` is allowed only in a worktree whose .env was written by the env script with its own port prefix and compose project name; the run resets and reseeds the database that the .env names. If the .env names the shared dev database: STOP. Set the reset flag off only when you hold state on purpose.
A6. New specs three times: each new or changed spec with `--repeat-each=3` on such an own stack. One red in 3 = not ready. New unit-test files run once in A3 and once in the A4 call; no 3 single runs (3 lock takes).
A7. Review: `code-review` high + `security-review` + `code-review-skill`; `pstack:thermos` for money, stock, permissions. Each review agent gets the CI-RISK focus block (hem-fable-chain section 4). Diff secret scan clean: `git diff <remote>/dev... | rg -n -i "BEGIN [A-Z ]*PRIVATE KEY|AKIA[0-9A-Z]{16}|(api[_-]?key|secret|password|token)[\"' ]*[:=] *[\"'][^\"']{12,}"` = 0 hits, or each hit named as a test fixture. Findings fixed test-first, then A3 and A4 again on the new commit (A5 again only when the fix touches product code).
A8. One push. First fetch the remote; if `git merge-base --is-ancestor <remote>/dev HEAD` fails, dev moved: merge, run A4 again (and A3 when the merge touched shared packages or a seed), new proof sha. Then push once. No second push while the run is live, unless that run is already red. No PR work on a release/* branch name. At most 2 CI runs live on the box, then a push waits.
  Before a push, a merge or a re-run: `bash scripts/ci/box-guard.sh --for <kind> --wait && <the command>`; on exit 75 write a blocker row, do not loop; without the guard script: A1 by hand.
A9. Ready line: `<name> ready for the laptop: repo __PRODUCT_REPO__, branch <b>, sha <s>.` then the 8-line LOCAL PROOF block below.
A10. Dispatcher rule (lead, manager session, final agent). The dispatcher RUNS these itself before the push and pastes the output; it does not trust the typed lines:
  1. `git rev-parse <b>` equals the proof sha.
  2. Fetch the remote, then `git merge-base --is-ancestor <remote>/dev <b>` exits 0.
  3. Disk: push only when the box guard says OPEN (22G free); without it: `df -BG --output=avail / | tail -1` shows 22G or more.
  4. `cut -d' ' -f2 /proc/loadavg` and the two `gh run list` counts of A1. Load over 18 is reported, not refused, while A1 says report-only.
  5. `sha256sum __OPS_DIR__/scratch/preflight/<sha8>-a3.log | cut -c1-12` equals the A3 line and `grep -c "commit <sha8>" __OPS_DIR__/scratch/preflight/<sha8>-a3.log` is 1 or more. The same two commands on `<sha8>-a5.log` (grep for `<sha8>`).
  6. When step 2 made the builder merge again: the dispatcher runs the A4 call itself.
  Any check fails: answer `refused: A<n> <what>` and do not push. About 10 s without step 6. A re-run of a branch older than 2 days: merge fresh dev and do A0 to A6 again first.
Short lane (a PR of 3 files or fewer with no product code: docs, skills, a test-only fix): A0, A1, A2 short form, `pnpm preflight --ref <b> --fast`, A4, A7 secret scan, A8 to A10. The A3 line says `fast lane: <files>`; A5 and A6 say `fast lane`.
```
LOCAL PROOF sha <merged tip sha> | base <remote>/dev <sha> <green, or red: test ids = INHERITED>
A1 box: <n> G free, load5 <x>, ci runs live+queued <n>, waited <min>, at <hh:mm>
A2 impact: 13 rows (or short form: rows ...), <h> hits, <k> tests
A3 preflight: gates <pass>/<fail>, unit tests <pass>/<fail> | log __OPS_DIR__/scratch/preflight/<sha8>-a3.log | sha256 <first 12 of sha256sum of that log>
A4 git-state: <n> files <pass>/<fail>, lock wait <min>, after merge <sha>
A5 e2e: FULL all shards (or the approved lane) <pass>/<fail>, <minutes> min | log __OPS_DIR__/scratch/preflight/<sha8>-a5.log | sha256 <first 12>
A6 new specs x3: <ids> <pass>/<fail>
A7 review: clean, or <n> findings fixed test-first | secret scan: 0 hits
```

- Proof reds that pass alone: a red in the full local proof is not "order noise" until the FULL shard that held it is green on the fix; a release that adds an e2e spec reruns that whole shard before the push.

## B. Changing CI itself (ci.yml, runners, timeouts, shards, preflight)
- Read the CI architecture document of the repo first (docs/.../CI-Architecture.md). Each CI change names its
  fundamental (parallel, cache, small discrete runs) and the minutes it saved, measured against the baseline.
- Before the edit: `rg -l "<job name or script line>"` over the CI config tests and the replay script. Every file in that list is in the same PR, or the PR body says why not. Then `pnpm ci:replay --plan` and `pnpm preflight --ref <b>`. The rg is the rule.
- One CI change per PR, own test ID asserting the config; never mixed with feature code.
- A PR's CI runs the PR's own ci.yml: a fix to CI can prove itself on its own PR.
- Timeouts sized for a loaded box: time of the last green run of that job (`gh run view <id> --json jobs`) x 1.5. A PR that adds over 200 tests or a step over 2 minutes states the job time and the limit in its body; when time x 1.5 is over the limit, a CI-only PR raises the limit first. Many red runs end in a job timeout but few have it as first cause: fix the first red before the limit. Runners share one box: count total load, not per job.
- Never widen a test's tolerance or timeout only to go green; find why it is slow first.
- Never use GitHub-hosted runner minutes when the team has a cap: every workflow runs on self-hosted runners, and a guard test in the repo refuses hosted runner labels.

## C. After EVERY failed or cancelled GitHub CI run: retro (mandatory, same hour)
1. Pull every failed job log: `gh run view <run> --job <id> --log-failed` (cancelled: `gh api .../jobs/<id>/logs`).
2. Classify each red: CODE (product bug) / TEST (spec bug) / INFRA (load, disk, docker, preflight, timeout) /
   FLAKE (passes on rerun, name the cause) / CONFIG (ci.yml, gates) / PRE-EXISTING (also red on dev).
   Read section E first: a listed test is FLAKE, named, and its row gets the run id.
   A red on a PR that does not touch the test's module: do NOT re-run first. (1) Read the last 20 runs of that test with the CI monitor script, or by hand (the last 10 runs). (2) Red on 2 shas or more: add an entry to the known-flakes register and open a ticket, then one re-run of the failed jobs under the box guard re-run rule, with its class comment (# class=FLAKE). (3) First red ever: one re-run with the note 'FLAKE-NEW <ticket>'. Never loosen a count or a limit without the cause.
   Second reds that no case owns get a ticket each only after the run database shows them red outside INFRA runs.
3. Check: would section A have caught it locally? If yes, which step was skipped. If no, add a step to A. Name the miss class (STAMP-MISS, RULE-MISS, RUN-MISS, MAP-MISS, BOX, FLAKE-NEW). RULE-MISS = add the rule line to the impact-map rules test-first in the same hour. A lesson row with no rule line or gate is not done.
4. Run the `retro` skill scoped to this run (why it got past local, how long it cost).
5. Fix test-first in the owning chunk (hem-parallel-release step 3).
6. Update THIS file: one row in the lessons table (date, run URL, class, cause, rule added) and change A/B if a rule
   changed. Copy the file to every machine that holds a copy so all boxes match.
7. Each Monday (by the CI monitor script, or by hand): for the last 7 and 14 days count (a) PR first attempts and reds: `gh run list --workflow ci --event pull_request --json databaseId,headSha,conclusion,attempt --limit 100`, first run per head sha; a run green only after a re-run and a superseded cancel count red; (b) the same for dev push runs; (c) PR bodies with the 8-line LOCAL PROOF block whose A3 log exists on the build server; (d) reds whose proof block said green for the step that covers them (the checklist lied or was faked). Write the 4 numbers as one row in section D. (d) over 0 goes to the owner the same day.

## D. Lessons (append one row per retro; newest last; the row goes at the end of THIS table, above section E, never at the end of the file)
Starter rows below are the kinds of failure that cost the most; replace the examples with your own run links.
| # | Date | Run / PR | Class | Cause | Rule added |
|---|---|---|---|---|---|
| L1 | - | example | INFRA | unit-test job cancelled at its timeout on a loaded box, suite never finished | timeout = last green time x 1.5 (B) |
| L2 | - | example | INFRA | e2e preflight: dev server could not serve modules at high load | A1 load under 18; max 2 full local gates at once; close stale agent stacks |
| L3 | - | example | PRE-EXISTING | a test id owned by two files on dev, id-ratchet red | A3 test-id gate before push |
| L4 | - | example | CODE | a shared test-setup change broke another test file | A4 full unit tests when shared setup changes |
| L5 | - | example | FLAKE | graphics-heavy e2e under software rendering on a loaded box | move to a non-blocking job |
| L6 | - | example | TEST | a click waited 15 s on a slow page | use the house waits, not raw clicks |
| L7 | - | example | CONFIG | merged red, dev blocked a day | merge only green |
| L8 | - | example | INFRA | root disk 97%, docker build cache 64 GB | A1 disk check; prune build cache |
| L9 | - | example | PROCESS | reds found one 2 h GitHub run at a time | section A local gate before any push |
| L10 | - | example | INFRA | one node process grew to 52 GB, box froze, e2e shards exit 137 | A1 memory cap and watchdog |
| L11 | - | example | INFRA | a push over ssh dropped: the pre-push hook ran 10 min with no traffic | run the pre-push checks before the push command opens the connection |
| L12 | - | example | TEST | a spec clicked the first option of a list that a one-company org defaults | pick by name, never by position |
| L13 | - | example | INFRA | dev push ran beside other heavy runs, load 70 on 24 threads | A1 load queue also before a dev push run |
| L14 | - | example | COST | hosted runner minutes used up by test workflows on hosted labels | all workflows self-hosted; guard test (B) |

## E. Known flaky tests (one row per test; the list only shrinks by a fix). Owner of this section: the manager session; it opens the tickets.
Count source: the CI run database of your monitor (distinct red PR and push runs per test id).
| Test | Kind | Red runs | Last red | Ticket | State |
|---|---|---|---|---|---|
| <test id> | e2e or unit | <n> | <date> | <ticket or none> | <cause open, or the fix> |
Rules:
1. A red test on this list, on a PR whose diff does not touch its area: do not open a fix branch from that PR and do not edit the test in that PR. Re-run the failed job once (A1 first) and add the run id to the row. The run still counts as a first-attempt red; this rule saves hours, not the rate. Look first as section C step 2 says, then the one re-run. A test that guards money is not under this rule: its red blocks the PR.
2. A test NOT on this list that is red on 2 shas whose diffs do not touch its area: the manager adds a row and opens a ticket in the same hour, with both run ids.
3. A row with a last red inside 14 days gets a fix task through hem-fable-chain. The fix is a cause, never a longer timeout or a looser count (section B).
4. A row leaves the list when its fix is merged and 14 days pass with no red. Never by age alone.
5. Section C step 2 reads this list first: a listed test is FLAKE, named, with its row updated.

## F. Monitor and weekly loop
- Take CI numbers from the monitor's status file (or the gh run list counts of section C step 7). Do not use memory.
- To see the history of one test, run the monitor script with `--test <ID>` (or read the last 10 runs by hand).
- Do not report a chat line that is older than 36 h. Say: CI monitor dead since <date>.
- Each Sunday the monitor ranks the cases again and writes proposed lesson rows. An agent adds the true rows to section D.
- PR red over 20% or dev push red over 10% opens one ticket for each rule.
- Red over 35% for 2 days adds an alert line to that ticket. It does not hold a PR.

## G. 3-day learner
Rule of the owner: every 3 days a scheduled review reads the last 2 weeks of changes and updates the exact current
setup, with no human step.
- Home: a private ops folder holds the learner script, its cron entry and its reports.
- Report: a dated REPORT.md (+ metrics.json, changes.json) and one ticket row per run.
- History: a git repo with one commit per direct edit (kind, target, run ids, date).
- Revert one edit: run the learner script with `revert <history commit>` (it copies the old bytes back, commits).
- Rule (6 lines):
  1. Direct edits: lesson rows with run-id evidence (D, G), runner and cache numbers inside fixed bounds (allow file).
     Model-written rule rows and flaky rows (E) = proposals only (report + ticket) until the owner decides.
  2. In-repo CI files: own branch feature/<date>-ci-learn-<slug>, carrier PR into dev, full local proof first.
  3. Merge into dev only through the repo's owner-merge script on green CI, never with the owner-only flag.
  4. Never a direct push to dev, never `gh pr merge` by hand, never --no-verify; a refused door = a report row.
  5. Validator and cap: at most 5 changes a run; no mode word, owner number (load limit, slots, disk floor,
     memory cap, live runs), section A0..A10, merge policy or docs moves. Over cap or refused = proposal + ticket.
  6. Model text never becomes code, a script or a setting value; only typed rows with a run id land here.
- The cron cannot reach the laptop copy of this file: the lead relays it after each run that changed it.
