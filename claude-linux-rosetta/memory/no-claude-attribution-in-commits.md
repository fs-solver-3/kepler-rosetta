---
name: no-claude-attribution-in-commits
description: The user does not want a Claude co-author or attribution line on git commits pushed to their GitHub
metadata:
  node_type: memory
  type: feedback
  originSessionId: 0c2691c7-3ae5-4fdc-9c76-bf5428e2c96c
  modified: 2026-12-25T17:50:33.185Z
---

Do not add a `Co-Authored-By: Claude ...` trailer (or any other Claude attribution) to commit messages in this workspace.

On 2026-12-25, after I had pushed the first commits of `fs-solver-3/kepler-rosetta` and `fs-solver-3/street-tree-inventory` with that trailer, the user wrote "remove the claude committer". I rewrote both single-commit histories without the line and force-pushed them.

**Why:** the user did not give a reason. My reading: they want the repositories to show only their own account as author; the Rosetta platform also has a check that the instruction is written by the author, so AI attribution on this work is unwelcome.

**How to apply:** write commit messages with no attribution trailer, and author them as the repository-local identity ([[rosetta-github-repo]]). The user said this once, about these commits; I am treating it as standing for this workspace, and by the same reading I would leave the "Generated with Claude Code" line off pull request descriptions here too.
