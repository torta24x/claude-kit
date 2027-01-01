# __PROJECT__

Project rules for Claude. The global rules come from ~/.claude/CLAUDE.md (claude-kit/global).
Text in ASD-STE100. Lines 100 characters maximum.

## Summary (4 lines)
- What: __ONE_LINE__
- Stack: __STACK__
- Run: `__RUN_COMMAND__`
- Test: `__TEST_COMMAND__`

## Standards in force (5, from claude-kit)
- Chat replies: task tables, format in ~/.claude/CLAUDE.md "Output style".
- Pages and artifacts: ~/.claude/artifact-pages.md. Start from claude-kit/artifact-page/template.html.
- Information shape: ~/.claude/information-output.md.
- Questions to the owner: grill page from claude-kit/grill-page (index.html + q.js).
- Feature or bug fix: test first; TDD evidence table in each PR.

## Project rules (add below, one line each, with the owner word and date)
- __RULE__ (owner __DATE__ "__WORDS__")
