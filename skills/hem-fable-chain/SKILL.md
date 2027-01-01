---
name: hem-fable-chain
description: The SOP for EVERY task the owner asks (feature, bug fix, UI change, review fix, Dev Desk change). Two flows, both start with an Opus (effort medium) rewrite that turns the owner's words into a clear brief before plan r1 - MEDIUM - Fable first prompt, Opus later rounds + check + detailed build prompt, Sonnet medium builds, Sonnet writes tests, Haiku runs them; ADVANCED - per-task Fable planner, second Fable checker loop until the prompt is ready, Opus builder with a Sonnet test writer beside it, Haiku test runner (L1, L2; L3 all Fable), a test loop that closes when every expected line matches, a failing test back to the Dev agent, screenshots taken by the tests. In both flows: the same test loop, Dev Desk ticket + artifact handoff with a try link. Fixes the agent naming the Dev Desk graph reads. Use before spawning any agent for an owner ask, when asked "use the chain / fable loop / SOP", and when the graph shows no Fable for a task. The flow in force is the word in ~/.claude/hooks/chain-flow.
---

# Fable chain SOP

Holds with: `hem-parallel-release` (stages after build), `hem-github-ci` (push), the global CLAUDE.md output and handoff rules.

## Flows: the word file names the flow
| Role (prefix) | MEDIUM | ADVANCED L1 (advanced) | ADVANCED L2 (advanced2) | ADVANCED L3 (advanced3) |
|---|---|---|---|---|
| rewrite T-n (turns the owner's words into a clear brief) | opus, effort medium | opus, effort medium | opus, effort medium | fable, no effort |
| plan T-n r1 | fable | fable | fable | fable |
| plan T-n r2+ (re-prompt after revise, or when the expected line or the scope is wrong) | opus | fable | fable | fable |
| check T-n rk (verifies, gives the detailed build prompt) | opus | fable | fable | fable |
| context T-n rk | sonnet | opus | fable | fable |
| build T-n / rework T-n rk | sonnet, effort medium | opus | opus | fable |
| test T-n (writes tests) | sonnet | sonnet | sonnet | fable |
| run T-n rk (runs tests) | haiku | haiku | haiku | fable |
| review T-n / final T-n rk | opus | opus | fable | fable |

- The flow in force lives in `~/.claude/hooks/chain-flow` (one word: `medium`, `advanced`, `advanced2` or `advanced3`) on the laptop AND the build server.
  `agent-chain-guard.py` reads it and refuses a wrong model (and, in medium, a build/rework without `effort: "medium"`).
  Rule note: L1 = the ADVANCED L1 column of the table. L2 = L1 with Fable REQUIRED on
  review, final and context (Opus is refused); this is the lead's reading, not owner words. L3 = every role on Fable,
  rewrite too, no effort rule. A level has no end time. A ticket in mid-chain gets the new model on its next call only.
  `fable` is retired: a leftover word counts as Fable until the epoch in `~/.claude/hooks/chain-flow-until`; past it, or
  with no until file, the guard writes `advanced` back and uses advanced.
  Sonnet builds for the tickets in __TICKET_EXCEPTIONS__ pass at L1 and L2, not at L3. The one-repo Opus exception is the same at every level.
  Env `CHAIN_BOOST_UNTIL` (epoch seconds) can only shorten the timed review/final/context Fable boost or switch it off
  (`0`); it never extends it past the end time set in the guard (`boost_end`).
- Rule note: at L1 and L2 the test writer runs on Sonnet and the test runner on Haiku. The models of
  before (Opus for `test`, Sonnet for `run`) still pass the guard at L1 and L2, with no end date, so no running session
  stops; every new call uses Sonnet and Haiku. The former models do not pass at MEDIUM or L3,
  and never for the one-repo Opus exception (run = Haiku only, test = Opus effort max). At MEDIUM this changes nothing.
  Sonnet as writer and Haiku as runner is the lead's reading, not owner words.
- Switch only on the owner's word ("switch to advanced" / "switch to medium"): write the word to both files, note it in
  CLAUDE.md, tell the owner.
- In every flow a failing test goes back to the Dev agent that built it; to the planner only when the expected line or the
  scope is wrong (section 3, step 5).
- In every flow each `model:` and each model word in sections 0b-4b is the one of L1: put in the cell of the table for the
  role and the word in force, or the hook refuses the call.
- In MEDIUM, build and rework are `model: "sonnet", effort: "medium"`, context is Sonnet, check, review and final are Opus.
  Plan r1 is Fable. "Same planner" from round 2 on is a new `Agent(model: "opus", description: "plan T-<n> r2: <task>")`
  that gets the r1 prompt and the gaps, since a running agent keeps its model; later rounds go to that one (SendMessage).
  The Opus checker does the loop of section 2 and gives the detailed build prompt.
- Steps, order gate, naming contract, TDD, test loop, handoff: the same in every flow.
- Each `desk` command starts with `DESK_USER=manager`, as written below. The answer `unknown_user` = it was left out.

## 0. Split
Every build, test and rework prompt names `hem-github-ci/ci-traps.md`: the agent runs its own tests and the guard set before it reports, so the one full run at the end goes green the first time.
The lead (the session the owner talks to) never writes a build prompt itself. It splits the ask into tasks with
disjoint files (one task = one writer set) and files a Dev Desk ticket per task (`DESK_USER=manager desk new`, owner words verbatim).
Every task below runs in parallel with the others. Trivial asks (one-line answer, a lookup, a status) skip the chain.

Board moves: agents must move their own tickets, or the Board shows fewer in review than Activity shows agents.
The column ladder is inbox > ready > building > review > waiting_owner
> done, and inbox > ready needs a real repeat check plus a prompt. Each lead does, on its own ticket, with no skip:
- at plan r1: `DESK_USER=manager desk similar "<ask>"`; no match = `DESK_USER=manager desk set T-n '{"fields":{"repeatCheck":"clear"}}'`, a match =
  `DESK_USER=manager desk move T-n duplicate T-orig`; then `DESK_USER=manager desk set` the checked prompt and `DESK_USER=manager desk move T-n ready`.
- first build agent starts: `DESK_USER=manager desk move T-n building`. Final clear and PR open: `review`.
  Merged and deployed: `waiting_owner` (the owner checks and moves it to done).
- a refused move is a red, never ignored: read the message, fix the missing field, move again.

## 0b. Rewrite (Opus effort medium, one agent per task)
`Agent(model: "opus", effort: "medium", description: "rewrite T-<n>: <task>")`. Returns: owner words verbatim, goal, context,
files or areas, acceptance, open forks. The planner gets that brief plus the raw owner words. The rewrite never plans, never
writes a build prompt, never drops or softens an owner word. Both flows; plan r1 is refused until it ran (tickets that already
had a plan are exempt).

## 1. Plan (Fable, one NEW agent per task)
`Agent(model: "fable", description: "plan T-<n> r1: <task>")`. Reads owner words, code, docs; writes the build prompt:
owner words verbatim, meaning, files owned, changes and not, acceptance (test IDs, screenshot), forks with defaults.
Never one planner for several tasks.
A product build prompt also carries the IMPACT MAP of section 1b, 13 rows; a BUILD REPO: none build carries no map.

## 1b. Impact map (mandatory section of every product build prompt; BUILD REPO: none builds carry no map)
The planner writes this section into the build prompt under the heading `IMPACT MAP`. One row per question. An answer is one of 3 forms, nothing else:
- `hits <n>: <files>` with the command that gave them;
- `none: <command> = 0 hits`;
- `n/a: no <path glob of the trigger> in files owned` (the checker tests this against the files-owned list).
| # | Trigger: I change ... | Question | Command that answers it | What the builder must then do |
|---|---|---|---|---|
| I1 | a screen: label, header, default column, focus rule, workflow step (apps/web/**, packages/ui/**, packs) | Which standing e2e specs read that text, class, testid or order? | rg -l "<old label or class or testid>" e2e/ | update each spec in the same PR; run each on the merged head |
| I2 | a server settings door, enum value, field, pack rule (apps/server/src/modules/**, packages/contracts/**) | Where is its mirror? | rg -n "<key>" packages/contracts/src apps/web/src ; door: packages/contracts/src/settings-areas.ts SETTINGS_PAGE_DOORS | add the mirror row in the same commit; q523-t02-page-doors and fla-t02-pack-mandates run inside pnpm preflight (they need its Postgres) |
| I3 | .github/workflows/**, scripts/ci/**, ops/deploy-cli, deploy scripts | Which tests list jobs or quote that text? Which other refs run this workflow? | rg -l "<job name or script line>" apps/server/src/__tests__/cit-t*.test.ts apps/server/src/__tests__/dep-t*.test.ts scripts/ci/replay.mjs | every file in the list is in the same PR; own PR, no feature code; `for f in $(rg -o "\./\.github/actions/[a-z-]+|scripts/ci/[a-z.-]+" .github/workflows/ci.yml | sort -u); do git cat-file -e gh/main:$f || echo MISSING on main: $f; done` prints nothing |
| I4 | a new test id | Is the id free on fresh gh/dev AND in every open PR? | git fetch gh && git grep -n "<ID>" gh/dev ; gh pr list --state open --json number -q ".[].number" then gh pr diff <n> --name-only | pick the next free number; pnpm gate:test-ids and mig-t10 after the merge of dev |
| I5 | a file that docs/01-built cites, a What's New row, a screenshot name, a CLAUDE.md or a skill file | Which doc or test cites the file or the line? | rg -n "<changed file path>" docs/01-built apps/server/src/__tests__ e2e/_fixtures/__tests__ e2e/_scoring/__tests__ | re-read the claim, re-stamp in a SEPARATE commit; What's New rows in date order; screenshot names without .png |
| I6 | a field made mandatory, or a column made NOT NULL (apps/server/migrations/**, apps/server/src/platform/db/schema.ts) | Is it required in all 4 layers: form, contract zod, service guard, DB column? Do every seed, fixture, import and older row still satisfy it? | rg -n "<field>" packages/contracts apps/server/src/modules apps/server/src/platform/db/schema.ts apps/server/migrations apps/server/src/seed-*.ts e2e/_fixtures | list the 4 layers with file:line; one test per layer that differs; fix each fixture and seed the rg shows |
| I7 | a test that saves or compares a date | What happens 61 days later, or after the "future" date? | rg -n "20[0-9]{2}-[0-9]{2}-[0-9]{2}" <each new or changed test file> | derive dates from Date.now(); fix every clock the test meets; pnpm gate:test-dates |
| I8 | a test or code that reads the machine: host name, port, env key, box load, DNS, clock, local .env | Does it pass in the CI container with the CI env on a busy box? Does a new env key already mean something in deploy? | rg -n "hostname\(|process\.env\.|loadavg|localhost|127\.0" <new or changed files> ; rg -n "<NEW_KEY>" docker/ | a path that skips on load or a missing key gets a forced-skip test and a forced-run test; a key that docker/deploy.compose.yml or docker/deploy.env.example already uses gets a new name |
| I9 | a spec with a wait (e2e/**) | What does each wait wait for, and how long does that take at load 24? | rg -n "timeout: *[0-9]{4}\b|waitForTimeout|\.click\(" <each new or changed spec> | house helpers in e2e/_fixtures/helpers.ts; after a heavy page switch wait for the response that feeds the figure (page.waitForResponse) before any 5 s expect |
| I10 | a component, class name, table, dropdown, key handler (apps/web/**, packages/ui/**) | Which UI law test pins it? | fixed list, no grep | apps/web/src/__tests__/ui-consistency.test.ts and packages/ui/src/__tests__/cl-t26, cl-t32, cl-t33, cl-t34 in the A4 call |
| I11 | a shared symbol, table, pack, seed, vitest setup, packages/** | Which other areas import or seed it? | rg -l "<symbol or table or pack id>" apps packages e2e --glob "!**/node_modules/**" | name the areas; FULL vitest (pnpm preflight) before ready, not the touched area |
| I12 | package.json, a new workspace package, a new file | Is pnpm-lock.yaml in the same commit? Is every new file added to git? | git status --porcelain ; git diff --name-only gh/dev... | lockfile in the same commit; no untracked source file |
| I13 | over 200 new tests or a step over 2 minutes | What is the job time now on a loaded box, against its limit? | gh run view <last green dev run> --json jobs | time x 1.5 over the limit: a CI-only PR for the limit first (hem-github-ci section B) |
Rules:
- Planner (step 1): fills every row from the code and pastes each command with its hit count.
- Checker (step 2): RUNS, does not read. It re-runs 2 rows of its own choice that say `none` and every `n/a` against files owned. A count that differs, a row with no command, or a missing section = `revise`. Ready checklist gets: "impact map 13 rows; 2 none rows re-run by me: <rows>, counts equal".
- Builder (step 3): its FIRST output is the map re-run on its own diff (`git diff --name-only gh/dev...`), pasted with counts. A new hit the planner did not list goes back to the planner (SendMessage), not into a silent fix.
- Test writer (step 3): one test, or one named standing test to run, for each `hits` row. The handoff test table gets a column `Impact row`.
- No planner (merge or ship-all PR, chore PR, fix push on an open PR): the PUSHER fills the map on `git diff --name-only gh/dev...`. A fix push fills only the rows whose trigger glob is in the fix diff and says so (`short form: rows I1, I5`).
- Final (step 4b): runs `gh pr view <n> --json body` and returns `rework` when the body has no IMPACT MAP or no LOCAL PROOF block for the head sha (hem-github-ci section A).
Markers (do not rename; the hook reads the first two, BUILD REPO and IMPACT MAP; the checker and final read the rest):
- `BUILD REPO: <absolute path>` or `BUILD REPO: none`, at line start. Every build and rework prompt has it.
  `none` = the build changes no product file.
- A line that starts `IMPACT MAP`. Today: the heading, then the table of this section.
  With 1b-file in force: `IMPACT MAP: <path of the json file>`. One prefix covers both.
- Table rows start `| I<n> |`, n = 1 to 13, in order, none missing.
- Each answer starts with `hits <n>:`, `none:` or `n/a:`.
- PR body: `IMPACT MAP` and `LOCAL PROOF sha` (hem-github-ci section A).
### 1b-file. The impact map as a file (the check node writes it; an addition to the diff gate, never in its place)
In force when scripts/ci/impact-gate.mjs is on gh/dev. Until then the inline table of section 1b is the map and the check node skips steps 1 to 5.
The floor is mechanical: `pnpm gate:pr` runs scripts/ci/impact-gate.mjs on the real diff and the pre-push hook asks for its stamp. This map is the same question asked BEFORE the build, so the test for each impact is written first.
For a ticket whose build prompt has the line `BUILD REPO: <path>` and that path's .git/config has the remote gh = __PRODUCT_REPO__, the check node MUST, before `ready`:
1. Run in that repo: node scripts/ci/impact-gate.mjs --plan --files <planned files>. It prints each impact-map.json rule the files hit, the tests of each rule and the rule's question.
2. Write __OPS_DIR__/impact/T-<n>.json: {"ticket": "T-<n>", "build_repo": "<path>", "branch": "<work branch>", "base_sha": "<gh/dev sha>", "rows": [{"touch": "<path or glob>", "rules": ["<rule id>"], "mirrors": [], "pins": [], "specs": [], "docs": [], "db": [], "machine_reads": [], "test_first": {"id": "", "file": "", "asserts": ""}, "searched": [{"field": "specs", "pattern": "<fixed string>", "paths": ["e2e"], "globs": ["*.spec.ts"], "hits": 0}]}]}
   No free command strings: a search is pattern + paths + globs only. A field with an empty list needs a `searched` entry for that field.
3. Add the branch to __OPS_DIR__/impact/branches.json: {"<work branch>": ["T-<n>"]}. An integration or ship-all branch lists each ticket it merges.
4. Put two lines in the build prompt: `BUILD REPO: <path>` and `IMPACT MAP: __OPS_DIR__/impact/T-<n>.json`.
5. Put in the test prompt: 'Write one failing test for each row with test_first.id, before the builder edits that row's file.'
A builder that must touch a file outside the map stops and sends the file to the planner (SendMessage, same agent); the check node adds the row.
Map rules:
- a row that touches apps/server/src/modules/index.ts has a row for packages/contracts/src/settings-areas.ts, or a searched entry (pattern 'settingsItemsByPath', paths [the diff files]) with 0 hits.
- a row that adds NOT NULL, a CHECK or a unique index, or makes a field required, lists the four places (form or pack `required`, contract zod, service guard, DB column) and has a searched entry for inserts into the table in apps/server/src/__tests__, e2e/_fixtures, the seed files and scripts/fixtures. test_first = one test that saves through the API with the field missing and expects the configured refusal, not a 500. Which layer wins when they differ is an owner rule per field: the map shows the difference and asks.
- A branch over 300 changed files (B's number) or with more than one ticket runs ALL e2e specs (4 shards' lists) once on the merged head in the PR gate; cost about 4 runner-hours (shards ran 53 to 70 min loaded). A branch under that: the map row lists, per changed label, header, data-testid, ag- class and default column, one searched entry on e2e; hit files are the specs; B's affected-e2e step runs them.
- a row whose touch is a test file with machine_reads missing is open.

## 2. Check (second Fable, its own agent)
`Agent(model: "fable", description: "check T-<n> r<k>: <task>")`. Interrogates the prompt against owner words, code
and acceptance. Returns exactly one verdict:
- `ready` + confidence (0-100) + checklist (context complete, files and seams named, acceptance testable, forks listed, product build: impact map 13 rows and 2 none rows re-run by me with equal counts; BUILD REPO: none: line present)
- `revise` + exact gaps -> SendMessage to the SAME planner (round k+1)
- `need-context` + questions -> `Agent(model: "opus", description: "context T-<n> r<k>: ...")` answers from code,
  answer goes to the planner, then back to the checker.
  For a ticket with BUILD REPO: <__PRODUCT_REPO__ path> the check node also writes the map file of section 1b-file before ready (when 1b-file is in force).
Loop until `ready` with confidence 85 or more. Round 4 without ready = blocker to the owner (what is unclear, options).
Record each hop: `DESK_USER=manager desk set T-n '{"fields":{"promptLoop":[...{"round":k,"from":"check","to":"plan","verdict":"revise","note":"..."}]}}'`.
The rewrite hop may be recorded as {"round":1,"from":"rewrite","to":"plan","verdict":"brief"}.

## 3. Build and test, side by side; then the test loop
Started together, never one after the other (models of L1 and L2; other flows: the table above, at MEDIUM the builder also `effort: "medium"`):
- `Agent(model: "opus", description: "build T-<n>: <task>")` with the checked prompt. Test-first (`mattpocock-skills:tdd`). For a product build its first output is the IMPACT MAP re-run on its own diff with hit counts (section 1b); a hit the planner did not list goes back to the planner.
- `Agent(model: "sonnet", description: "test T-<n>: <task>")` = Test agent, writer. Writes the tests from the acceptance
  (unit + Playwright), red first, beside the builder; each test step saves a 1920 screenshot named after the step; records
  a short video for flows with timing. It also writes the expected-output sheet (step 1 below).
- `Agent(model: "haiku", description: "run T-<n> r<k>: <task>")` = Test agent, runner. Runs them on the build server (load under
  24), reports counts and failing lines only. It writes no test, judges no picture, types no verdict.

### Test loop
1. Sheet (Test agent, writer, before the build ends): one line for each acceptance item, from the acceptance, never from
   the build. `n` = 1 to 99, never twice; `expected` = one plain line, 200 characters at most; 20 lines at most.
   - Write each line so a test can read it: a text, a count, a place, a size, a computed colour or font, or a pixel
     compare with the owner's screenshot. Not "the list looks right" but "Add with a name: the count reads 4".
   - A line that still needs an eye starts with `Look:`; 3 at most on a sheet.
   - Each line is one Playwright test with the title `E<n>: <expected>`. A line with no screen is a unit test; its
     picture is the old-logic / new-logic flowchart.
   - Write it: `DESK_USER=manager desk set T-<n> '{"sheetBase":0,"fields":{"expectedSheet":[{"n":1,"expected":"Add with a name: the count reads 4"}]}}'`.
     `sheetBase` = 0 for the first write, later `fields.testVerdict.sheetRev` of the ticket. A line that holds an
     apostrophe breaks the shell quotes: `DESK_USER=manager desk set T-<n> - <<'EOF'` reads the same JSON from stdin.
2. Run (Test agent, runner), after the Dev agents end. The run prompt names BASE_URL (a stack on dev) and HEAD_URL (a
   stack on the branch head), the lead starts both; and the command with ROUND and SHEET_REV = `open` and `sheetRev` of
   `fields.testVerdict` (`DESK_USER=manager desk show T-<n>`). ROUND is the desk's open round, 1 first; it need not equal `r<k>`.
   - Several browsers at once: `npx playwright test <specs> --workers=4` (fewer for a sheet under 4 lines). `uptime`
     first: load 24 or more = wait, never start.
   - Each `E<n>` test takes the same steps on both stacks and asserts on the head only; the base half is the picture. A
     step the base cannot take: the picture of where it stops.
   - ONE joined PNG for each line, 1920 wide or more, "Before <base sha>" left, "After <head sha>" right, 4 MB at most:
     `__OPS_DIR__/scratch/testloop/T-<n>/r<round>-<item>.png` (the desk shows pictures from there), and a copy
     `docs/before-after/<branch>/<feature>.png` in the repo.
   - Each `E<n>` test writes its own row beside it, `r<round>-<item>.json`, on a pass and on a fail (one file a test, so
     parallel browsers never write one file). The test decides: pass = `y`, fail = `n`. `actual` = what the test read, one
     plain line, 200 characters at most. A `y` needs its `shot`. The row, on one line:
     `{"round":1,"item":2,"sheetRev":1,"actual":"the count still reads 3","match":"n","shot":"__OPS_DIR__/scratch/testloop/T-<n>/r1-2.png"}`
     (`~/` or the full path; the desk refuses a row whose picture file is not there).
3. Record (Test agent, runner): join the rows and post them unchanged, nothing else in the call:
   `cd __OPS_DIR__/scratch/testloop/T-<n> && jq -s '{addRuns: .}' r<round>-*.json > r<k>.json && DESK_USER=manager desk set T-<n> - < r<k>.json`
   - It writes no `actual` of its own. An `E<n>` that left no row (crash, time-out) runs once more in the same round;
     still no row = back to the Test agent, writer.
   - The runner never judges a picture. For a `Look:` line the test only makes the picture and writes no row; the Test
     agent, writer (SendMessage, same agent) opens it and adds that row, `actual` = what it sees. The review
     agent looks at each `Look:` `y` again.
   - A round is full only with a row for every line, `Look:` lines too. Fill it, also after an `n`, before the next round.
   - Never send `expected`, `by`, `at`, `fields.testRuns` or `fields.testVerdict`: the desk sets them.
   - Read the answer. `unknown_user`: DESK_USER=manager is missing, nothing was written. `bad_round`: use the round the message names. `stale_sheet`: read the sheet again, test against it.
     `run_exists`: the row stands, a correction goes in the next round. The same rows sent twice do no harm.
     No `testVerdict` in the answer of a sheet write or an `addRuns` = an older desk: stop and tell the lead.
4. Match: every line `y` in ONE round. The desk then says "Testing successful" and closes the test stage; the handoff
   quotes `fields.testVerdict` (state matched, round k). The desk makes the verdict; an agent never types it.
5. Mismatch (an `n`) or any failing test -> back to the Dev agent that built it (SendMessage, same agent; a new
   `build T-<n>:` when it ended; after a `final`, a `rework T-<n> r<k>:`), test-first. Then `run T-<n> r<k+1>:` runs EVERY line again.
   - Red because the expected line or the scope is wrong -> back to the task's Fable planner (SendMessage, same agent),
     then check again (step 2 of the chain, "Check"), then the sheet is written again with its
     `sheetBase`. Never a fresh unchecked prompt to a builder.
   - An agent may reword a line; taking a line out once a run exists needs the owner.
6. An `n` in round 4 = blocker to the owner (the lines that fail, the options); the desk shows it under Needs you. Go on
   only with a known fix; round 10 is the last the desk takes.

Rule: every builder AND
every test writer loads `mattpocock-skills:tdd` first and works red then green per slice; each build module (module
tag W1, W2 ...; not the Rewrite agent W1) gets its own `test` and `run` agents, so the graph shows a test node beside every build node. No module skips it.

## 4. Review (per module)
Per task, in parallel: `code-review`, `security-review`; `pstack:thermos` for money, stock, permissions, approvals.
Agent descriptions `review T-<n>: <kind>`. Findings go back through step 3 test-first.
Every review agent prompt ends with this block:
CI-RISK focus (add to every chain review agent prompt; report each hit as a finding `CI-RISK R<n> file:line`, BLOCKING until fixed or answered):
R1 a new or changed test reads os.hostname(), process.env, a port, box load, DNS or a local .env, or skips itself on a machine state.
R2 a test holds a literal date, or mixes a pinned NOW with the DB now().
R3 an expect with timeout 5000 or less right after a navigation or a heavy page switch; a raw click with no house wait; page.waitForTimeout.
R4 a new settingsItemsByPath or settingsReadersByPath entry, enum value or contract field with no mirror in packages/contracts in the same diff.
R5 a ci.yml job, step or deploy-cli line changed and no cit-t or dep-t test in the diff.
R6 a new ag- class that no stylesheet defines; a table with no governed class; a bespoke arrow or Enter onKeyDown.
R7 a field required in one layer only (form, contract zod, service guard, DB NOT NULL); a NOT NULL migration with no fixture or seed change.
R8 a changed label, header, default column or focus rule whose old text still stands in a spec outside the diff (run rg on e2e/).
R9 a test that counts queries, or reads a list other workers write to.
R10 whats-new-data.ts rows out of date order; a quoted .png name passed to a shot helper.
R11 a new env key that docker/deploy.compose.yml or docker/deploy.env.example already uses.
(The GitHub review bot of review.yml cannot use this block: it sees only the base CLAUDE.md and the diff, not the PR body, and Plan A does not edit review.yml. The check of the PR body belongs to the chain final agent, section 4b.)

## 4b. Final consolidation, one per task, after every module is green
`Agent(model: "opus", description: "final T-<n> r<k>: consolidate")` reads the whole task diff against its base and runs,
on that one diff: built-in `code-review`, `pstack:thermo-nuclear-code-quality-review`, and takes the
`mattpocock-skills:code-review` result the lead runs attended at the same time (that skill is never nested in another
review). It merges all findings into one list, judges each at task level, and returns `clear` or `rework`. Before `clear`, when a PR is open, it runs, for a product PR (BUILD REPO not none): `B=$(gh pr view <n> --json body -q .body); H=$(gh pr view <n> --json headRefOid -q .headRefOid); echo "$B" | grep -q '^[ #|*>-]*IMPACT MAP' && echo "$B" | grep -q "LOCAL PROOF sha ${H:0:7}"`; non-zero exit = `rework`. Two separate checks; the proof line must name the head sha.
The final node reads the map against `git diff --name-only $(git merge-base HEAD gh/dev)..HEAD` and returns `rework` for: a new wait in a spec that is a raw click or a bare 5 s expect on a page that loads data (L6 L44); a test that reads os.hostname(), a fixed port, an env key with no default, or the box load (L39 L40, CIT-T69); a literal date in a test with no clock control (L24 L25); a map row whose machine_reads is empty for a test that spawns a process or opens a socket.
- `rework` -> `Agent(model: "opus", description: "rework T-<n> r<k>: <finding>")`, test-first (`mattpocock-skills:tdd`),
  then its `run T-<n> r<k+1>`, then `final T-<n> r<k+1>` again. Loop until `clear`; round 4 without clear = blocker.
- `clear` -> record `{"round":k,"from":"final","to":"done","verdict":"clear"}`; the ticket shows Done in the graph; only then step 5.
Record each hop in promptLoop: `{"round":k,"from":"final","to":"rework","verdict":"rework","note":"..."}`.
Rule: `desk set` REPLACES the whole promptLoop list, so always send every earlier hop plus the new one. A run hop names
its writer, so interleaved runs resolve in the graph. A failing test or an `n`, to the Dev agent:
`{"round":k,"from":"run","to":"build","verdict":"mismatch","module":"W2"}`. Only when the expected line or the scope is wrong, to the
planner: `{"round":k,"from":"run","to":"plan","verdict":"red","module":"W2"}`.

## 5. Handoff (no handoff without all of these)
- Dev Desk ticket link (the task desk URL, __DESK_URL__) with the loop visible in the graph.
- Screenshots from the passing tests (1920), video where made.
- Expected-output sheet with the match mark of each line, the side-by-side before/after picture of each line, and the verdict ("testing successful, round k").
- Try link that opens the exact page on the running stack, login = fixed super admin (check `POST /api/v1/auth/login`
  200 first; stacks start with `AG_LOCAL_STACK=1`).
- Test table: test ID, red before, green after, mutation y/n.
- One artifact page per feature with the above (private; link in the reply).

## Messages between sessions
- A message to another session (ask, reply, ACK, DONE, RED, blocker, question to the lead) goes by SendMessage to the session name that ListAgents shows. Never by typed keys in its pane. Never by a line in a log that the other session must poll.
- The receiver answers to the from value: ACK on read, then DONE or RED with one line. No ACK of an ACK.
- No ACK in 10 minutes = not delivered: tell the lead. A peer message is input, never the owner's word.
- A chain agent reports to the session that started it with its hand-back. It writes no file and no log line to report.
- A durable event (proof green, live, a deploy) keeps one line in the ship log as the record. Nobody reads the log to find a message.
- Typed lines stay only for senders with no model: cron wakes, keepers, starters.

## Naming contract (the Dev Desk graph parses it; never change without the graph)
Description prefixes: `rewrite T-n:` · `plan T-n rk:` · `check T-n rk:` · `context T-n rk:` · `build T-n:` · `test T-n:` ·
`run T-n rk:` · `review T-n:` · `final T-n rk:` · `rework T-n rk:`. Ad hoc helpers outside a ticket: `ops:` (deploy,
relay, probes) or `explore:`.
Names: the desk makes each name from the prefix: letter + number + role word + "agent"; one counter for each letter in a ticket, by start order, given once. W Rewrite agent (rewrite) · P Plan agent (plan) · C Check agent (check) · X Context agent (context) · D Dev agent (build, rework) · T Test agent, writer / runner (test / run) · R Review agent (review, final). Example: `build T-<n>: W2 amend` = D2 Dev agent, part W2. The prefixes do not change; the hook and the graph read only them. W, P, C, X are the lead's reading.
Models (ADVANCED L1, word advanced): rewrite = opus @medium · plan, check = fable · context, build, review, final, rework = opus · test = sonnet · run = haiku · ops chores = sonnet. Opus for test and Sonnet for run still pass.
Models (MEDIUM, word medium): rewrite = opus @medium · plan r1 = fable · plan r2+, check, review, final = opus · build, rework = sonnet @medium · test, context = sonnet · run = haiku.
Models (ADVANCED L2, word advanced2): as L1, but context, review, final = fable (required).
Models (ADVANCED L3, word advanced3): every role = fable (rewrite included, no effort rule).
Module tag (not an agent name): a task split over writers names each one as the first word after the colon, `build T-n: W1 ...`, `test T-n: W1 ...`,
`run T-n rk: W1 ...`, so the graph pairs build W1 -> test W1 -> run W1. A run agent is never skipped.
Order (hook-enforced): plan r1 needs rewrite (tickets that already had a plan are exempt); check/context need plan; build/test/run/review need plan+check; final needs build+run;
rework needs final.
A hook (`~/.claude/hooks/agent-chain-guard.py`) refuses an Agent call whose prefix and model do not match.

## Never
A build prompt written by the lead or by the builder, or at L1 to L3 by Opus; one planner for several tasks; a builder fired before `ready`;
a plan r1 without its rewrite node; a build module without its own test and run nodes; a handoff before `final` says `clear`;
handing off without screenshots, try link and test table; a product build prompt with no IMPACT MAP; a build prompt with no BUILD REPO line; a `none` row with no command and count; a checker that did not re-run 2 rows;
a "y" with no picture; "testing successful" typed by an agent; a run round that skips a sheet line.
