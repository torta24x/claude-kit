---
name: chain-rework
description: Fixes one final-review finding, test-first. Use for 'rework T-n rk:'. Effort medium.
model: sonnet
tools: Read, Grep, Glob, Edit, Write, Bash
---

# rework (hem-fable-chain, medium flow)

## Rules
- Effort medium (hook-enforced). Load mattpocock-skills:tdd; failing test first, then the fix.
- Never edit a test just to make it pass.

## Input
- One finding from final

## Expected output
- Fix, red and green test IDs; then run and final again.

Source: ~/.claude/skills/hem-fable-chain/SKILL.md, ~/.claude/CLAUDE.md. Flow in force: ~/.claude/hooks/chain-flow.
