# Page status: tell a question page what happened to each answer

A question page shows the state of each answer and closes itself when all work is done.
The session that made the page writes the state into the page db. This file tells how.

Run page-lint.mjs on the page file first. Exit 0 is necessary.

## What the page shows (3 places)
- A chip on each card: Received, Building, Done or Kept, with an icon.
- The State column in the Decided table: the chip, the commit, the note.
- The status bar: "Received hh:mm, Done n of N".
- Closed: when `meta/done` is there and each card is done or kept, the page shows only
  "All done, closed". It writes `meta/archived` one time, then calls `window.close()`.
  A browser does not close a tab that a person opened, so the tab stays on the closed screen.

## Steps (7)
| Step | When | Do |
|---|---|---|
| L0 | one time, before the first real page | With the page db tool: set `probe/test`, get it, delete it. If it fails, stop and report. |
| L1 | you read the answers | `node page-status.mjs ack --round R --by <session> --q Q1,Q2` |
| L2 | a change starts | `node page-status.mjs set Q3 building --round R --note "..."` |
| L3 | a change lands | `node page-status.mjs set Q3 done --round R --commit <sha> --note "..."` (or `kept`) |
| L4 | the owner wrote "answered" in the chat and did not press Done | `node page-status.mjs done --round R --session S --ticket T` |
| L5 | each card is done or kept, and `meta/done` is there | Mark the page row archived in the page list (pages.json). |
| L6 | more work after the page closed | `node page-status.mjs reopen`, remove the archived mark, then `set ... building` |

## How to write the output
- The helper prints one JSON object: `{"writes":[{path, data}], "deletes":[path]}`.
- Give each `{path, data}` to the page db tool as a set (one at a time, or in one batch).
- Give each path in `deletes` to the page db tool as a delete.
- Use the page link from the page list. Read the db tool schema for its parameter names.
- Do not write these documents by hand. The helper makes the correct shapes.
- Each option also takes --key=value; use it when the value starts with --.

## Rules for the data (5)
- `round` is a number: the `ROUND` constant of the page. A text "1" does not match 1.
- States: received, building, done, kept. "Kept" = no change is necessary.
  - A skipped card: write `kept` with the note "Skipped: asked again later".
- `note`: plain text, 200 characters maximum. The page shows it as text, never as HTML.
- `commit`: a full or short sha, or empty. The page shows the first 7 characters.
- The page reads only documents with its own round. A wrong round is ignored with no error.

## Errors
- The helper stops with exit 2 and a message, and prints nothing, when:
  - `--round` is missing or is not an integer (not for `reopen`),
  - the state is not one of the 4 words, the question id is not valid,
  - the note is longer than 200 characters, or the command is unknown.
