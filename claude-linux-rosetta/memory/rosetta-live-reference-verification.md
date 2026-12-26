---
name: rosetta-live-reference-verification
description: "How the platform's reference-verification stage runs a Rosetta bundle, how slow it is, and how to size a verifier so the stage stays short"
metadata:
  node_type: memory
  type: project
  originSessionId: 0c2691c7-3ae5-4fdc-9c76-bf5428e2c96c
  modified: 2026-12-26T12:46:13.691Z
---

Observed on the live run of `street-tree-inventory` v2 on 2026-12-25 (task page, `runner-status.json` and console logs the user pasted).

- The stage runs the oracle three times (the three trials at once) and the nop three times, then the four controls as separate jobs one at a time, in the order shortcut, near-copy, perturbed, published-answer. Every trial repeats the whole grading.
- The platform took about 1.7 times as long per graded run as this machine (near-copy 52m 49s there, 30 min here; shortcut 22m 8s there, 13.6 min here).
- That run needed about 3h 15m for the stage and ended "canceled: Some reference attempts could not be graded" at 2h 52m with `cancel_requested: true` and no budget, stall or verdict stop. Every finished trial was as required. The user said on 2026-12-25 that they did not cancel it. The cause is not known.
- Harbor's Docker environment refuses a task whose declared `cpus` exceed the host's cores (this machine has 4), so a `[verifier.environment] cpus` above 4 cannot be run here as shipped.

State on 2026-12-25 17:05 UTC: the replacement zip for `street-tree-inventory` is `tasks/rosetta/tier2/street-tree-inventory.zip`, sha256 8a741144347532a6..., copy in `work/season-format-prototype/final_zip_8a741144/`. Its verifier runs two seasons at a time on 4 declared CPUs (oracle 13 to 15 min here, against 31 min in the cancelled upload); expected platform stage about 1.5 h. All seven Harbor trials passed as intended from the unzipped zip. The user uploaded this zip on 2026-12-26 (hash verified on their PC first); outcome of the live stages not known when this was written.

**Why:** the stage time is (oracle job + nop + four controls) x 1.7, so a verifier that takes half an hour locally makes the stage take over three hours, and the one run of that length did not survive.

**How to apply:** before calling a bundle ready, add up the local Harbor times of oracle, shortcut, near-copy, perturbed and published-answer, multiply by 1.7, and keep the total near an hour and a half or less (my own target, not a platform rule). If the verifier runs submitted programs many times, run several at a time and declare the verifier CPUs it needs, at most 4 so the shipped bundle can be validated here. The user can read live evidence on the task page under "Browse job directory" (`runner-status.json`, `<job>-console.log`). Related: [[rosetta-quality-over-volume]], [[rosetta-opus-mirror]].
