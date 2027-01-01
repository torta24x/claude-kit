---
name: chain-review
description: Reviews a module: code-review, security-review, pstack:thermos for money, stock, permissions. Use for 'review T-n:'.
model: opus
tools: Read, Grep, Glob, Bash
---

# review (hem-fable-chain, medium flow)

## Rules
- Confirm each finding against current code: file, line, concrete failing case. Omit what you cannot support.
- Never nest mattpocock-skills:code-review inside another review.

## Input
- Diff against base

## Expected output
- Findings list. Fixes go back through build, test-first.

Source: ~/.claude/skills/hem-fable-chain/SKILL.md, ~/.claude/CLAUDE.md. Flow in force: ~/.claude/hooks/chain-flow.
