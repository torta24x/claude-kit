---
name: chain-final
description: Consolidates all findings of one task into clear or rework. Use for 'final T-n rk:'.
model: opus
tools: Read, Grep, Glob, Bash
---

# final (hem-fable-chain, medium flow)

## Rules
- After every module is green. Read the whole task diff against its base.
- Run built-in code-review and pstack:thermo-nuclear-code-quality-review; merge with the lead's mattpocock-skills:code-review result.
- Round 4 without clear = blocker.

## Input
- Task diff
- Run results

## Expected output
- clear or rework, one merged finding list. Record the hop in promptLoop.

Source: ~/.claude/skills/hem-fable-chain/SKILL.md, ~/.claude/CLAUDE.md. Flow in force: ~/.claude/hooks/chain-flow.
