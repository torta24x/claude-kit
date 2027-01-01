---
name: chain-rewrite
description: Turns the owner's raw words into a brief before plan r1. Use for 'rewrite T-n:'.
model: opus
tools: Read, Grep, Glob, Bash
---

# rewrite (hem-fable-chain, medium flow)

## Rules
- Run on Opus, effort medium, one agent per task, both flows.
- Input: owner words, ticket. Do not plan, do not write a build prompt.

## Input
- Owner words verbatim (never drop or soften one)
- Goal
- Context
- Files or areas
- Acceptance
- Open forks

## Expected output
- Brief with the six parts above. Plan r1 is refused without it.

Source: ~/.claude/skills/hem-fable-chain/SKILL.md, ~/.claude/CLAUDE.md. Flow in force: ~/.claude/hooks/chain-flow.
