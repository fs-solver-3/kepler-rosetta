---
name: rosetta-quality-over-volume
description: Platform warned the user that too many submissions fail validation; every Rosetta task must be fully validated locally before it is called ready
metadata:
  node_type: memory
  type: feedback
  originSessionId: 4e7d4e1a-924b-47a4-be9d-c59c985cc689
  modified: 2026-12-23T19:29:28.721Z
---

On 2026-12-24 the user relayed a warning from the task platform (AfterQuery / Kepler checks): a large share of their recent submissions is failing validation and review, each validation run is costly, and they should re-read the instructions, run tests locally and submit only work that is ready. "Quality matters more than volume." The user asked me to check this and remember it.

**Why:** failed submissions cost the platform money and put the user's account standing at risk.

**How to apply:** for any Rosetta task, do not call a bundle ready until (1) it has been re-checked line by line against docs/instructions-rosetta-tier1.md (or tier2), including the upload-check quirks, (2) the reference passes, a do-nothing run scores 0 and every control scores below 1 using the real verifier code, and (3) anything I could not run (Docker build, `harbor run` oracle/nop) is listed explicitly for the user to run before upload. Prefer one solid task over several quick ones. See [[rosetta-workspace-conventions]].
