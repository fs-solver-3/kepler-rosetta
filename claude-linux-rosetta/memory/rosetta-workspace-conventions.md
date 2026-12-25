---
name: rosetta-workspace-conventions
description: "Where Rosetta tasks go, which domain the account can submit to, author facts, and the no-duplication rule against past_tasks"
metadata:
  node_type: memory
  type: project
  originSessionId: 4e7d4e1a-924b-47a4-be9d-c59c985cc689
  modified: 2026-12-23T19:29:35.977Z
---

Conventions the user set on 2026-12-24 for building Rosetta benchmark tasks in D:\0-Rosetta:

- Tier 1 tasks go in `tasks/rosetta/tier1/<slug>/`, Tier 2 tasks in `tasks/rosetta/tier2/<slug>/`. Guides: `docs/instructions-rosetta-tier1.md` and `docs/instructions-rosetta-tier2.md` (the submit page is appended at the end of each).
- The submit page says the account is approved only for the domain **Math and scientific ML** (fields: applied-mathematics, formal-mathematics [high need], operations-research, statistics). A task in another domain cannot be submitted, even though the user once answered "life sci / chem / materials" when asked their field.
- Author facts given by the user: name Phillip Nixon, email Philinixon010107@gmail.com, profile https://www.linkedin.com/in/Phillip-Nixon. organization Red Ventures (Senior AI & Software Engineer since 2019, Charlotte NC; 7+ years applied ML, Python/TensorFlow, from the resume the user showed). Write relevant_experience only from these facts; do not invent domain experience.
- `D:\Work\Kepler\past_tasks` holds 27 earlier platform submissions by another author (physical-sciences domain). The user wants new tasks to avoid duplicating them; the platform treats reworded or re-filed copies as duplicates. Check a new idea against their `task.toml` descriptions first. They follow an older, looser spec, so they are not format templates.
- Workspace moved to /home/desktopuser/Work/kepler-rosetta (Linux) on 2026-12-23; Docker works there, Harbor and uv are not installed. The old Windows machine (D:\0-Rosetta) had neither.

**Why:** these were each corrected or supplied mid-session and would otherwise have to be restated.

**How to apply:** start any new Rosetta task from these facts. See [[rosetta-quality-over-volume]].
