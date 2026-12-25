---
name: rosetta-github-repo
description: Where the Rosetta workspace is on GitHub and how to commit and push it; the workspace root is an ordinary git repository
metadata:
  node_type: memory
  type: reference
  originSessionId: 0c2691c7-3ae5-4fdc-9c76-bf5428e2c96c
  modified: 2026-12-25T17:48:59.815Z
---

The workspace `/home/desktopuser/Work/kepler-rosetta` is an ordinary git repository (`.git` at the root, created by the user on 2026-12-25) tracking https://github.com/fs-solver-3/kepler-rosetta (private, branch `main`). The account is the one `gh` is logged in as on this machine (`fs-solver-3`, SSH key `~/.ssh/id_ed25519`). To push new or changed files, from the workspace root: `git add -A && git commit -m "..." && git push`.

- On 2026-12-25 the user asked in turn: "push this folder into github", "push this folder totally into github" (the whole workspace), "push new files into github", "make sync between local and remote github". They expect the editor's source control view to show the workspace in sync with GitHub, so use the root repository, not a hidden git dir.
- Commit identity is set in the repository only: `fs-solver-3 <64692273+fs-solver-3@users.noreply.github.com>`. No global git identity exists, and the user's email stays out of commit metadata.
- `.git/info/exclude` holds `/work/*.git/`. `work/street-tree-inventory.git` is the metadata of a second, earlier repository, https://github.com/fs-solver-3/street-tree-inventory (private, the task folder only, work tree `tasks/rosetta/tier2/street-tree-inventory`). It duplicates part of the workspace repository; the user had not said whether to keep it, and the token has no `delete_repo` scope.
- Never put a `.git` directory or ignore file inside a task folder: zip builders walk the whole folder. Empty directories are not stored by git. `work/t15.pkl` (66 MB) draws GitHub's large-file warning but is accepted.
- A push snapshots other sessions' task folders as they are at that moment and must not change anything in them ([[rosetta-other-sessions-tasks]]).
- Private visibility and the repository name were my choice; the user specified neither. An empty folder `claude-linux-rosetta` appeared in the workspace root at the same time as the root `.git`; I did not create it and do not know what it is for.
