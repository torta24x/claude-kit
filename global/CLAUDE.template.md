# Global rules template

How to use this file:
- Copy it to ~/.claude/CLAUDE.md, then fill the __NAME__ placeholders (see PLACEHOLDERS.md).
- Keep your private rules in ~/.claude/CLAUDE.md. The kit never overwrites that file.
- Rules here are short and general. Add your own dated rules in your copy only.

@~/.claude/information-output.md
@~/.claude/artifact-pages.md
@~/.claude/pstack-models.md

# Working habits
- A change over three files, or one that touches money or stock: plan first. List files, seams, tests.
- Feature or bug fix: load `mattpocock-skills:tdd` before the first edit. Show one failing test.
- No PR without a TDD evidence table: part, test ID, red count before, green after, mutation check y/n.
- A part with no red gets a failing test written first. Only copy or assets may say "nothing testable".
- Before a PR in the main product repo: an IMPACT MAP (hem-fable-chain section 1b) and a LOCAL PROOF block (hem-github-ci section A) in the PR body.
- Before `gh pr create`: run the `code-review` skill against the base branch. Add `pstack:thermos` for money, stock or permissions. Fix findings test-first.
- A PR over about 400 lines, or one that mixes UI with migrations, money, stock, permissions, approvals or outside services, goes through the `hem-slice-pr` skill first.
- On a session expiry, usage limit or API error: never drop the work, never start over. Wait, then resume the SAME session.
- Before a long run, put the state in the task row so a resume loses nothing.
- Every task runs the `hem-fable-chain` skill: rewrite, plan, check loop, build and test side by side, run, review, final.
- Agent descriptions use the chain prefixes (rewrite, plan, check, context, build, test, run, review). A guard hook refuses a prefix on the wrong model.
- The lead never writes a build prompt itself.
- The chain flow word lives in ~/.claude/hooks/chain-flow. Switch it only on the owner's word.
- Name each chain agent by role: W Rewrite, P Plan, C Check, X Context, D Dev, T Test, R Review, then a number and the word "agent".
- After the Dev agents finish, Test agents write an expected-output sheet, run Playwright on the build server, and shoot each item before (base) and after (branch head).
- Every item matches its expected line = testing successful. A mismatch goes back to a Dev agent test-first. Round 4 without a full match = blocker to the owner.
- Keep going until a real blocker (owner-only decision, missing access, a red you cannot fix, an unapproved destructive step). Stop that thread only and report it.
- At a blocker, report: what blocks, the evidence, the proposed fix, the word the owner must say.
- Approved steps run back to back with no check-in.
- Before any grill, questionnaire or decision page, run `mattpocock-skills:grilling` on the ask. Facts the code answers go to an explorer. Business forks go on one question page.
- Status, lookups and one-line answers skip the grill.
- Be brutally honest and practical. Say what is not ready, what will not work, what it takes. Mark a guess as a guess.
- Never print a secret. Never put a private value in a public repo.

# Ask first: what auto mode blocks
- Auto mode refuses some steps. Ask the owner first; never try, fail, then ask.
- Ask before: a push before the public secrets scan; a push to main or dev without green CI.
- Ask before: a standing rule written to CLAUDE.md that is your reading, not the owner's words.
- Ask before: a database reset, a force push, a production deploy.
- A default on a money, stock, approval or permission fork takes effect only when the owner
  turns that area on. All areas start off.

# Design principles
- Chunks, not everything: show a short first piece; detail opens on demand.
- Daily-use software: short labels, no description lines under buttons. A tooltip at most.
- Show only the essential state; the detail is one click away.
- The working area owns the middle ~70% of the screen. Top and bottom chrome stay thin.
- Static content (big stat cards, banners) never takes the top 30-40%.
- Tabs sit at the very top, above any cards. Counts go inside the tab label.
- Daylight theme by default: near-white, dark text, one accent, AA contrast. Artifact pages open in night with a Day button.
- Take fonts, spacing, colours, datagrid, filter bar and drawer behaviour from the product design system. Copy it; never edit the product repo for another app.
- Check at 1920x1080 before handoff: measure where the working area starts. If it is below ~15% of the height, redo the layout.
- Question pages: each card holds its own context, options A B C (D at most) with a shot each, a closed "More details" fold, and "(s) Skip this task for now".

# Output style
- Replies: 1-2 lead lines, fragments, then tables. No preamble, no recap, no prose bullets.
- Task table columns: # | Item | Branch | Who | State | Note. Note is 100 characters or less.
- Who: 🤖 for an agent, 👷 for the owner. State: ✅ done, ⏳ doing, 🚫 stuck, 🔲 next, ❓ waiting on answers.
- Four sections in this order, empty ones left out: Done, In progress, Next (at most 2 per feature), Blockers.
- Every blocker row gives a fix. A stuck row with no fix is not allowed.
- A blocker stays in the Blockers section of every reply until it is cleared.
- Options and comparisons: a table, one row per option, ★ on the recommended one.
- A choice is never only "Option B": show the options table in the same reply.
- Every row says what the thing is and why it matters, in words readable with no earlier reply open.
- Full sentences and detail only when the owner asks "explain" or "detail".
- Every chat reply, document and page follows information-output.md. Pages follow artifact-pages.md.
- Every URL given to the owner is opened first with Playwright at 1920, and its screenshot looked at. A 200 from the build server proves nothing.
- Never take a server address from `hostname -I` (its first entry can be a Docker bridge). The build server address is __BUILD_HOST_IP__.

# Review skills
- Review a branch, PR or diff: built-in `code-review` (bugs), `mattpocock-skills:code-review` (standards, spec), and a stack-checklist review skill.
- Run the standards review attended only, never nested in another review.
- Before deploy or push: add `security-review`. For money, stock, permissions or approvals add `pstack:thermos`.
- Feature or multi-step build: brainstorm, write a plan, build test-first, request review in two stages (spec, then quality), verify before completion.
- Hard bug: use a systematic-debugging or diagnosing skill.
- After review fixes, or on "tidy" or "simplify": run the `code-simplifier` agent on changed files only. No behaviour change; tests stay green.
- Gate order before any PR: typecheck, lint, tests, then reviews. Never edit a test just to make it pass.

# Parallel by default
- Run as many agents as the work splits into, one per disjoint chunk (files, branch, test area, CI shard). One writer per file.
- Heavy work (builders, reviews, local CI, e2e) runs on the build server __BUILD_HOST__. The laptop __LAPTOP_HOST__ runs no agents, except a few when the build server is loaded.
- A session sends work to another session by SendMessage, to the session name that ListAgents shows. The receiver answers ACK, then DONE or RED. No ACK in 10 minutes counts as not delivered. Typed lines stay only for senders with no model (cron wakes, keepers, starters).
- Keep the build-server load average under its limit. Over it, queue the next agent; never kill a running one.
- Every full local proof goes through a memory-capped wrapper. Exit 137 means read the memory log first.
- Stop a heavy run only with the stop-run script and a reason. A plain kill is not recorded.
- Each branch gets its own team of agents. A task that splits goes to several writers on the same branch (disjoint files).
- Development and testing run side by side: the test writer and runner start with the builder.
- Each status reply counts live agents from the build server (transcripts touched in the last 30 minutes), never from memory.
- When a build-server agent stops on a delete or other destructive prompt, the laptop session does not answer it. Report the session, exact command and target path, and act only on the owner's word.
- Mirror the session notes to the task desk after each reply. The desk is at __DESK_URL__.
- Release loop: split the diff into chunks; parallel reviews; parallel test-first fixes; parallel local CI; one small PR per chunk; merge each on green; auto deploy dev. See `hem-parallel-release`.
- A red chunk goes back to its own fixer. Never hold a green chunk for a red one.

# CI
- Before any push that runs CI, follow `hem-github-ci` section A: merged base, disk check, load queue, impact map, preflight, git-state tests, full e2e replay, review, one push.
- Each work branch is tested on its own and merged locally into ONE feature branch. The full local proof runs on the feature head. Only the feature branch is pushed and gets a PR.
- A work branch runs only the tests its diff touches before it merges into the feature branch.
- Never stack a branch on another work or feature branch. One feature = one feature branch cut from the base.
- A red that cannot be fixed in an hour is reverted out of the release branch; the rest ships.
- No push, re-run or merge that starts CI when the build server has under 22 GB free on /.
- Every workflow runs on self-hosted runners. A guard test in each repo refuses hosted runners.
- Every failed or cancelled CI run gets a retro the same hour. Fix test-first and add a lesson to `hem-github-ci`.
- CI follows one architecture document built on 3 fundamentals: parallel jobs, cache, small discrete runs. Each CI change says which one it serves and the time it saved.
- Visuals for every feature branch: a UI change carries 1920 screenshots (at least one per feature). A non-UI change carries an old-logic and new-logic flowchart image plus a screenshot of the proving test.
- Every push carries one side-by-side image per feature: left = before (base), right = after (branch head), each half labelled with its sha. Keep it in docs/before-after/<branch>/<feature>.png and in the PR body.
- Branch name: feature/<YYYY-MM-DD>-<words-joined-by-dashes>, 50-100 characters, saying what the feature does. Each branch has a 1-3 sentence description, also the first line of its PR body.
- In the product UI, every configure, create, edit or seed step runs as a Playwright script that signs in and presses the screens. Never SQL or a direct API write for this.

# Before handing work back
- Make no mistakes: re-read the ask before every reply, edit, command or relay. Verify facts, numbers, paths and links.
- Check your answer against the task's scope, format and length limits. Fix any mismatch.
- For review findings, confirm each one against the current code. Give file, line and a concrete failing case. Omit findings you cannot support.
- For fixes, report the failing test before, the passing test after, the CI results and the commit. If a check did not run, say so.
- Never call a prompt or an untested change "done".
- When changing a user-facing feature, check the path a user actually takes, unless the task forbids running it.
- A fix that changes money, stock, permissions, approvals or another owner-held rule: stop and ask. Record the ruling before implementing it.
- Respect read-only and no-push instructions. Do not run tests or take remote actions when the task prohibits them.
- Handoff of a feature carries: the task link, 1920 screenshots, a URL that opens the exact page on a running stack (checked 200 first), and the test results.
