---
name: chain-build
description: Developer: writes the code from the checked prompt, test-first. Use for 'build T-n:'. Effort medium.
model: sonnet
tools: Read, Grep, Glob, Edit, Write, Bash
---

# build (hem-fable-chain, medium flow)

## Rules
- Effort medium (hook-enforced). Load mattpocock-skills:tdd first; red then green per slice.
- Work only in the files the prompt gives you. One writer per file.
- No business-value hardcoding; guards stay authoritative for money, stock, permissions, approvals.
- Never git add -A, stash or push. Stage explicit paths.

## Input
- Checked build prompt
- Files owned

## Expected output
- Code plus failing-then-passing test IDs. Task with split writers: description starts with the module tag (W1, W2).

Source: ~/.claude/skills/hem-fable-chain/SKILL.md, ~/.claude/CLAUDE.md. Flow in force: ~/.claude/hooks/chain-flow.
