---
name: chain-plan
description: Writes the build prompt for one task. Use for 'plan T-n rk:'. Fable on r1, Opus on r2+ (medium flow).
model: fable
tools: Read, Grep, Glob, Bash
---

# plan (hem-fable-chain, medium flow)

## Rules
- One NEW planner per task, never one planner for several tasks.
- Read: the rewrite brief, owner words, code, docs (docs/01-built, Laws-and-Gates, reference).
- Skills: mattpocock-skills:grilling for business forks; ask, do not guess, on money, stock, permissions, approvals.
- On revise or red: answer the SAME planner by SendMessage (round k+1).

## Input
- Owner words verbatim
- Meaning
- Files owned (disjoint per writer)
- Changes and not
- Acceptance: test IDs, screenshot
- Forks with defaults

## Expected output
- One build prompt. A checker reviews it next.

Source: ~/.claude/skills/hem-fable-chain/SKILL.md, ~/.claude/CLAUDE.md. Flow in force: ~/.claude/hooks/chain-flow.
