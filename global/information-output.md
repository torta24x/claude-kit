# Information output principles 

How Claude shows information in every repo, on every surface.
Applies to: chat replies · documents · app pages · artifacts · reports.
Design source: the house design system, v2.7.

## Summary: 8 principles

```mermaid
flowchart LR
  A[Heading] --> B[Summary with counts]
  B --> C[Bullets, 2-3 levels]
  C --> D[Same-shape items → table]
  C --> E[Flow / relation → diagram]
  E --> F[Process → animation]
  B --> G[Cards with counts]
  G -->|click| H[The items behind the count]
  H -->|click| I[One item's detail]
```

| # | Principle | Rule in one line |
|---|---|---|
| 1 | Short lines | 50-100 characters per line, never more |
| 2 | Bullets first | ~70% of content is bullet points |
| 3 | Heading then bullets | every block opens with a heading |
| 4 | Hierarchy with counts | 2-3 levels; each parent sums what is under it |
| 5 | A picture with every data block | flowchart, relation chart, UML, animation |
| 6 | Tables for same-shape items | many items with the same fields → one table |
| 7 | Cards that drill down | a count on a card opens the items it counts |
| 8 | One look everywhere | house-design-system fonts, spacing, colours, icons, layout |

## 1. Short lines (1 rule)
- Each line: 50-100 characters at most.
- One idea per line; split long thoughts into sub-bullets.
- No paragraphs. A line that wraps twice is a defect.

## 2. Bullets first (3 rules)
- About 70% of any output is bullet points.
- Bullets are points, not sentences glued together.
  - Fragments are fine; grammar is expendable.
  - Lead with the fact, then the reason.

## 3. Heading, then bullets (2 rules)
- Every block starts with a heading that names the topic.
- Under the heading: bullets, a table or a diagram. Never a wall of text.

## 4. Hierarchy with counts (4 rules)
- Use 2-3 levels: point → sub-point → sub-sub-point.
- A parent line always carries a summary of what is under it:
  - a count ("Tests: 42 pass, 3 fail"),
  - or the one figure that matters ("Load: 14 of 18").
- Readers move in and out: the top level alone must make sense.
- Headings carry counts too: "## Blockers (2)".

## 5. A picture with every data block (4 kinds)
- Any process, flow or relation also gets a visual. Visuals help decide fast.
  - Flowchart: steps and decisions (Mermaid in Markdown and chat).
  - Relation chart: what links to what (owners, dependencies).
  - UML: classes, sequences, states for code.
  - Animation: required on app and document pages for any process.
- Chat cannot animate: use a Mermaid or ASCII flowchart; the page gets the animation.
- Diagrams drill down too: clicking a node opens that step's detail.

## 6. Tables for same-shape items (3 rules)
- Use a table when several items share the same fields.
  - Tasks: # · Item · Branch · Who · State · Note (the chat format in CLAUDE.md).
  - Options: one row per option, ★ on the recommended one.
- One table per feature or workstream, each under its own heading.
- Cells stay short (Note ≤ 100 characters).

## 7. Cards that drill down (4 rules)
- Show key figures as cards: big number, label, small trend or status.
- Every count on a card is a link to the items it counts.
  - "20 agents running" → click → the list of those 20 agents.
  - One agent → click → its detail; back returns to the list.
- Cards highlight themselves: status colour with icon and label, never colour alone.
- Everything links to everything: card ↔ list ↔ detail ↔ graph node.

## 8. One look everywhere: house design system v2.7 (6 areas)
- Source: the product repo packages/ui/tokens.css (v2.7) + "Design Tokens.md".
- Full review: the design review note in the product repo.
- Font
  - IBM Plex Sans; Plex Mono only where characters must be told apart.
  - Numbers in tables use tabular figures.
- Type scale (px): 11 badges · 12 meta · 13 body · 14 section · 16 title · 18 hero.
  - Weights 400 / 500 / 600 only.
- Spacing: 4 · 8 · 12 · 16 · 20 · 24 · 32 · 40 · 48 px.
  - 16 between sections and cards; 8 from label to control.
- Colour: through tokens only; light and dark themes complete.
  - Brand blue #0969dd (dark #4d9dff); status good / warn / critical / info.
  - Status always with icon + label; text never uses chart series colours.
- Shape: radius 4 / 6 / 10; 1 px hairlines; 2 px focus ring only.
- Motion: 100 / 150 / 200 ms; respect reduced motion.
- Icons: lucide, 16 px in rows, 20 px in navigation, stroke 1.75.
- Layout: top bar + dark side rail + one main stage; one scroller per view.
  - Widths as viewport share in clamp(); fixed px only for controls and icons.
  - Phone (< 640 px): grids become card lists; touch targets ≥ 44 px.
- Components to reuse: tabs · segmented control · data grid · filter bar · chips.

## How each surface applies it (3 surfaces)
| Surface | Must have | Visual | Drill-down |
|---|---|---|---|
| Chat reply | 1-2 line lead, headings, task tables, short bullets | Mermaid/ASCII flow when 3+ steps | links to files, pages, tickets |
| Document | heading tree, summary counts, bullets, tables | diagram per process; animation on a page | linked sections, ticket links |
| App page | cards with counts, tables, house tokens | flowchart + animation for processes | card → list → detail → back |

## Check before sending (6 checks)
- Any line over 100 characters?
- Any paragraph instead of bullets?
- Every parent line and heading carries a count or key figure?
- Every flow or process has a diagram (and an animation on pages)?
- Every count on a page clicks through to its items?
- Fonts, spacing and colours from house tokens only?
