---
name: hem-portfolio
description: Rebuild and publish the owner's build portfolio (artifact page, PDF) with fresh numbers and screenshots. Use when the owner says /hem-portfolio or /portfolio, asks for the portfolio, a build showcase, or wants it as PDF.
---

# /hem-portfolio: the build portfolio

One page that shows what was built and how: speed numbers, modules, grouped screenshots,
agent and ship flowcharts, annotated reply style, skills used, token use and cost.
Live page: __ARTIFACT_URL__. Republish there; never make a second page unless asked.

Everything lives in `__OPS_DIR__/portfolio/`:

| File | Does |
|---|---|
| `portfolio.sh [copy-dir]` | the whole rebuild in one allow-listed command |
| `run.sh` | tokens per day and model, skill runs; laptop and build server over ssh (`__BUILD_HOST__`) |
| `out/commit_months.txt` | refresh with plain git: `git -C "<repo>" log --format=%ad --date=format:%Y-%m > out/commit_months.txt` (the git guard hook refuses git inside scripts) |
| `page/template.html` | the page; placeholders `__DAYS__ __MONTHS__ __MODELS__ __SHOTS__ __SKILLS__ __COUNTED__ __RDATE__ __SELF__` |
| `page/shots.json` + `page/shots/*.jpg` | screenshots: `{src, group, title, desc}` (title max 28 chars, desc max 50 chars, ASCII); groups: modules, settings, innovative, uml, chains; aim 6 / 6 / 6 / 3 / 1 so rows of 3 stay full; drop a shot with empty data rather than fill a row |
| `skills_sources.json` | skill groups: name, match (prefix ends with ":"), use, source, GitHub url |
| `build.py <artifact short id>` | fills the template into `page/index.html` |

## Run

1. ONE command, allow-listed in `~/.claude/settings.json` (no approval prompt): `bash __OPS_DIR__/portfolio/portfolio.sh <scratchpad>/pub`. It runs `run.sh`, refreshes `out/commit_months.txt`, runs `build.py`, copies `index.html` + `shots/` to the given folder. Add new steps INSIDE `portfolio.sh`, never as loose shell commands, so they stay prompt-free.
2. No number is typed in `page/template.html`. Every tile is a `__PLACEHOLDER__` filled by `build.py` from the collected usage and repo data. A new tile gets a placeholder in the same change. After a build, `grep -oE "__[A-Z_]+__" page/index.html` must print nothing.
3. Screenshots only when asked or older than a month: run two background agents in parallel. Use the system Chrome with Playwright, one login, then storage state; never print the login. Highlight AT CAPTURE (outline the feature, dim the rest); never crop after.
4. `publish_files` patch onto the published page from the copy folder of step 1.
5. PDF: tell the owner Share, Export, PDF on the page; or use the `make-pdf` skill if a file is needed.
6. Reply: link, what changed, numbers that moved (old to new).

## Safety (public page)

- Demo data only: projects, vendors and records named Demo, ZZ or probe. Never real customer names, phones, e-mails, tax ids, real money totals.
- Never show the task board columns (tickets name ports, ssh, databases) or any address, port or home path.
- Look at every screenshot before publishing it.
- Spend is an estimate until invoices are given; label it so. API value is computed, not paid.
- Quote published benchmark numbers as published; never edit them.

## Page rules

- Speed first; one person directing AI agents; name only, no job title or company under it.
- Palette: white, black, greys, one orange accent; no yellow; no CI pass-rate numbers.
- Screenshots at 150%, grouped: modules, settings, innovations, dev tools.
- Low text, more infographics; a deck only after the page is approved.
- Skills as cards 4 a row (name, runs, source link), two sections: own skills, and GitHub plus built-in.
- Model colours follow the task desk (`--m-fable`, `--m-opus`, `--m-sonnet`) on the daily chart, model bars and flow graphs.
- Working style = a real reply rendered by `chat/reply.html` + `chat/shot.mjs` to `page/shots/chat-reply.jpg`.
- Every image opens a lightbox gallery (next, previous, arrows, swipe). Gallery in sections, 3 a row, whole shot shown (4:3 frame, contain), each with a bold feature name and a one-line description up to 50 chars.
- Section rail and the 1240 px column centre together as one block at 1740 px and wider.
- The page is dark only on the portfolio night grid (tokens night: #101418, lines 4% every 40 px, 2% every 8 px) with a Day button.
- No home paths or script paths in the footer.
- When the owner changes the page, edit the template or build script and this section in the same turn.

## Nightly and auto publish

- A nightly job at 03:00 runs `__OPS_DIR__/portfolio-nightly/nightly.sh`: bump the skill count, run `portfolio.sh`, write `page/BUILT`.
- A SessionStart hook can republish the page after a restart; a restart that drops the session cron must not freeze the page.
- A v2 page (reader-first: hero with 4 outcome numbers) is built by `make_v2.py` from the same template; keep the original link.
