# Artifact page standard (all repos)

Every artifact page, document page and report page that Claude builds, in every repo.
Works with ~/.claude/information-output.md (house design system look, counts, tables). This file wins on pages.

## Rules (14)

### 1. Language: ASD-STE100 (Simplified Technical English)
- The aerospace documentation standard (asd-ste100.org).
- Instructions: 20 words maximum, command form ("Run", "Open", "Set").
- Descriptions: 25 words maximum, one topic in each sentence.
- Active voice. One word for one meaning; the same word for the same thing on all the page.
- Approved simple verbs (do, make, show, use, start, stop, keep, send). No "ensure", "leverage", "utilize".

### 2. Layout: copy the portfolio page (reference page: __ARTIFACT_URL__)
- Reference code: __OPS_DIR__/portfolio/page/template.html (rail CSS "Section rail", SECS spy JS).
- Centred body: content max 1240 px in the middle of the screen; on wide screens nothing hugs the left.
- Section rail on the left, next to the body (not at the screen edge on wide screens):
  - Timeline: a vertical line, a numbered circle for each section, the line fills to the section on screen.
  - Section names only. No counts or page numbers on the right of the rail.
  - A click goes to that section.
- Section headings carry no number (the rail circle has it).
- Background: the portfolio grid (40 px lines 4%, 8 px lines 2%), night page by default (
  "night default"), a Day button.
- Top bar: title, status, main action, Day button. Its content sits in the same centred column
  as rail + body (1472 px), not at the screen edges. On a phone the rail hides.
- Body panel: the centred body sits in a panel with a small visible padding (24 px) left and right.
- Bottom status bar, fixed, in the same centred column: section n of N, decisions answered,
  save state, updated date, text standard. "Section n of N" lives here, not in the rail.
- Start every page from ~/code/claude-kit/artifact-page/template.html.
  The template is a menu of parts, not a form: keep only the parts this page needs (rule 10).

### 3. Pictures that explain (at least 1 for each process)
- Flowchart for each process; animation on the page (respect reduced motion).
- Use different kinds where they help: relation chart, sequence, state, timeline, bar, table.
- A click on a diagram node shows that step's detail.
- Motion on every page: blocks rise in on scroll, card numbers
  count up, flow edges march, a dot walks the flow and each step pulses as the dot arrives,
  big-picture chips light in turn. All off under reduced motion.

### 4. Space between content blocks: 2x
- Take the normal space for that element, then use 2x between content blocks
  (section to section, card group to card group, diagram to table).
- Line spacing inside a block does not change.

### 5. Minimal text
- Short bullets and tables. No paragraphs. Cut each word that adds no fact.

### 6. Order: simple to complex
- Section 1 is the big picture: what it is, why, the main numbers, one overview diagram.
- Each next section adds one level of detail. Raw detail and reference tables go last.

### 7. Links to the underlying content
- Each count, card, step and table row links to the item behind it (file, ticket, page, commit).

### 8. Sources inline
- A source or reference sits as a link in the sentence that uses it, not only in a list at the end.

### 9. Clear structure and indent
- Show the hierarchy on the screen: section heading → sub-heading → indented items.
  - Indent each level 16-24 px. Put a thin guide line on the left of nested items.
  - Group related items in a card or a block with its own heading and a count.
- A parent line states the point. Its detail sits under it, indented, as short sub-points.
- No block of more than 5 lines of text without a break (sub-heading, list, card or table).
- Long raw text (a file, a log, a full spec) stays folded (closed details) with a Copy button.

### 10. Components fit the content
- Pick each part for what the content is. Do not fill the template for its own sake.
  - Owner decisions open → decision cards with ★. All answered → a short "Decided" table.
  - A process → a flow diagram. No process → no flow diagram.
  - Status or tasks → a checklist grouped by state (open, done) with icon and label.
  - Yes or no coverage → two columns ("Has it", "Misses it") with the reason under each item.
  - Same-shape items → a table. A comparison → an options table with ★.
- Remove each section, card, control and placeholder that has no use on this page
  (for example "Confirm ★ for all" when no decision is open).

### 11. Images open in a gallery view
- A click on any image opens a full-screen gallery, never a new tab and never the bare file.
  - Gallery: dark backdrop, the image large, its caption, "n of N", previous and next buttons.
  - Keys: Left and Right move, Esc closes. A click on the backdrop closes.
  - The gallery holds every image of the page, in page order.
- Use the gallery part of ~/code/claude-kit/artifact-page/template.html (marked "gallery:"). Do not write a second one.

### 12. Each question has a closed "More details" fold
- Order in a question card: question, one "Why it matters" line, then "More details" (closed), then options A, B, C.
- The fold has one closed part for each thing the question names (a feature, a ticket, a code word):
  - The feature: ticket number and title in words, branch, what was asked, what is built now.
  - Words used here: every short code on the card (M1, B3, Q6 b, tier, sealed) in plain words.
  - Screenshots or a mini map of the screen in question (red box on the fault).
  - Links: the ticket, the branch page, the test or the page that holds the full story.
- Never put a bare code ("M1", "B7", "Q6 b") on a card without its meaning in the fold.
- The open card stays short: the question and one line. The detail opens on a click.
- Question page frame:
  - Sticky status bar: Total, Answered, Open, a progress meter, "Only unanswered" (on by default), "Confirm ★ for all open".
  - Answered cards hide; a "Decided" table under the cards lists each answer and comment.
  - Options sit in a 2-column grid (2x2 for 4 options), each option box holds its text and its screenshot.

### 13. Done button on each question page
- Place: the sticky status bar, at the right end. One click, no second question.
- The click does two things:
  - It sends a comment to Claude, so the session that made the page wakes up (`comments.sendToClaude`).
  - It writes the db document `meta/done` = `{at, round, session, ticket}`. Com reads it and tells that tmux session once.
- The button then says "Sent to <session>" or "Saved; Com will tell <session>". If both fail, it says so.
- The page maker does three things:
  - Set `PAGE = {session, ticket}` in the script: the real tmux session name and the ticket.
  - Publish with `capabilities: {db: {}, comments: {}}` (add `user: {}` when the page uses it).
  - Add `{slug, session, ticket}` to `__OPS_DIR__/pages.json`. Do not remove the
    row. Mark it archived when the page is closed (rule 14).
- Use the block marked "done:" in ~/code/claude-kit/artifact-page/template.html. Do not write a second one.

### 14. Status and close on each question page
- The page shows what happened to each answer. The owner does not ask in the chat.
- The session that made the page writes the status into the page db (ArtifactData tool):
  - `meta/ack` = `{kind, round, receivedAt, by}` when it reads the answers.
  - `status/<qid>` = `{q, round, state, note, commit, at}` at each change.
  - States: received, building, done, kept. "Kept" = no change is necessary.
- The page shows the state with an icon and a label:
  - On each card and in the State column of the Decided table.
  - In the status bar: "Received hh:mm, Done n of N".
- Close: when `meta/done` is there and each card is done or kept, the page shows only "All done, closed".
  - The page writes `meta/archived` one time, then calls `window.close()`.
  - A browser does not close a tab that a person opened. The tab stays open on the closed screen.
- The session then sets "archived": true on the row in `__OPS_DIR__/pages.json`.
  - Com sends no card for an archived page.
- Make the db documents with `page-status.mjs` (claude-kit/artifact-page). Do not write them by hand.
- Use the block marked "status:" in ~/code/claude-kit/artifact-page/template.html. Do not write a second one.

## Check before publish (15 checks)
- Text in ASD-STE100? Any sentence over 20 (instruction) or 25 (description) words?
- Portfolio layout: centred body, timeline rail next to it, no counts in the rail, grid background?
- A diagram for every process, animated on the page?
- Space between content blocks 2x the normal space?
- Section 1 shows the big picture?
- Every count and card links to its items?
- Every source linked inside its sentence?
- house design system look (information-output.md section 8)?
- Hierarchy clear: headings, indented sub-points, guide lines, no wall of text?
- Each part fits the content; no forced or empty section, no dead control?
- A click on an image opens the gallery view (rule 11)?
- Each question has a closed "More details" fold that explains every code on it (rule 12)?
- A question page has the Done button, with the real session name and ticket, and a row in pages.json (rule 13)?
- A question page has the status block, and its session writes ack, status
  and the archive mark (rule 14)?
- artifact-page/page-lint.mjs of the kit exits 0 on the page (no double escape, cut text,
  repeated option letter or wrong star)?
