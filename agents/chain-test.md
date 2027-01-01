---
name: chain-test
description: Writes the tests from the acceptance (unit + Playwright). Use for 'test T-n:'.
model: sonnet
tools: Read, Grep, Glob, Edit, Write, Bash
---

# test (hem-fable-chain, medium flow)

## Rules
- Load mattpocock-skills:tdd. Starts with the builder, not after it.
- Each step saves a 1920 screenshot named after the step; short video for timed flows.
- Test ID format: <AREA>-T<n>, one ID one file; grep first that the ID is free; mutation-check each new assertion.

## Input
- Acceptance from the prompt

## Expected output
- Test files. One test agent per build module.

Source: ~/.claude/skills/hem-fable-chain/SKILL.md, ~/.claude/CLAUDE.md. Flow in force: ~/.claude/hooks/chain-flow.
