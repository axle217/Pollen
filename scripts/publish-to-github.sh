#!/usr/bin/env bash
# =============================================================================
# publish-to-github.sh — every git operation used to publish pollen to
# https://github.com/axle217/Pollen, in order, with the reasoning.
#
# This is a REFERENCE WALKTHROUGH of a one-time publish, not a routine task
# runner: step 6 (conflict resolution) was interactive and only applies when
# the remote repo was created non-empty. Read it, don't blindly re-run it.
# =============================================================================
set -euo pipefail

cd /mnt/Dev/Cal/pollen

# -----------------------------------------------------------------------------
# 0. During development: one commit per logical change.
#    `git add -A` stages everything (new, modified, deleted);
#    `-q` just silences the summary output.
# -----------------------------------------------------------------------------
git init
git add -A
git commit -m "Initial pollen scaffold: anonymous polls + key-gated REST API"
# ... later commits followed the same add/commit pattern:
#   "Add Dockerfile and docker-compose with Postgres"
#   "Add docker-compose dev overlay with live reload"

# -----------------------------------------------------------------------------
# 1. Check how we can authenticate to GitHub.
#    No `gh` CLI was installed; an SSH key was present and already registered,
#    so the SSH test greeted us with the account name (axle217).
# -----------------------------------------------------------------------------
ssh -T git@github.com || true   # "Hi axle217!..." — exits non-zero by design

# -----------------------------------------------------------------------------
# 2. `git init` named the branch "master"; the GitHub repo uses "main".
#    Rename locally so the histories meet on the same branch name.
# -----------------------------------------------------------------------------
git branch -m master main

# -----------------------------------------------------------------------------
# 3. Point the local repo at GitHub (SSH form, matching our auth method)
#    and try the obvious push. `-u` records origin/main as the upstream so
#    later pushes/pulls need no arguments.
# -----------------------------------------------------------------------------
git remote add origin git@github.com:axle217/Pollen.git
git push -u origin main || true
# → REJECTED (non-fast-forward): the GitHub repo was created WITH a template
#   .gitignore, so the remote has a commit our local history doesn't contain.
#   Local and remote are "unrelated histories".

# -----------------------------------------------------------------------------
# 4. Look before acting: fetch the remote history and inspect what's actually
#    in it. (Answer: one "Initial commit" adding a 223-line Python .gitignore.)
# -----------------------------------------------------------------------------
git fetch origin
git log --oneline origin/main
git show --stat origin/main

# -----------------------------------------------------------------------------
# 5. Replay our commits ON TOP of the remote's initial commit instead of
#    force-pushing over it. This preserves the remote commit and produces a
#    linear history. The alternative — `git push --force` — would have erased
#    the remote commit; avoided since it destroys history on a shared repo.
# -----------------------------------------------------------------------------
git rebase origin/main || true
# → CONFLICT in .gitignore: both the remote commit and our first commit add
#   that file with different content (an "add/add" conflict).

# -----------------------------------------------------------------------------
# 6. Resolve the conflict, then continue the rebase.
#    Resolution chosen: keep GitHub's comprehensive Python template and append
#    the one project-specific entry it lacked (pollen.db). After editing the
#    file by hand (or by script), staging it marks the conflict resolved.
#    GIT_EDITOR=true accepts the existing commit message without opening an
#    editor (this environment has no interactive terminal).
# -----------------------------------------------------------------------------
#   ... edit .gitignore: strip conflict markers, keep template, add pollen.db
git add .gitignore
GIT_EDITOR=true git rebase --continue
# NOTE: rebasing rewrites the replayed commits' hashes — the same changes get
# new IDs because their parent commit changed.

# -----------------------------------------------------------------------------
# 7. Push again — now a plain fast-forward on top of the remote's history —
#    and confirm the working tree is clean and in sync.
# -----------------------------------------------------------------------------
git push -u origin main
git status --short --branch   # "## main...origin/main" with no divergence
