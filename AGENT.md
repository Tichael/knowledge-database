# AGENT.md

Guidance for AI agents (and humans) working in this repository.

## Branch & pull-request workflow (required)

The `main` branch is **protected**. Direct pushes to `main` are rejected by the server
(error `GH013: Changes must be made through a pull request`). **Every change must land
through a pull request.**

**Required workflow:**

1. Create a feature branch off `main` — do not commit directly to `main`.
2. Commit your changes on that branch.
3. Push the branch and open a pull request targeting `main`.
4. Have the PR reviewed and merged.

**Suggested branch naming:** `docs/...`, `feat/...`, `fix/...`, `chore/...`
(short, descriptive, kebab-case).

> If you see `! [remote rejected] main -> main (push declined due to repository rule
> violations)`, you pushed to `main` directly. Move the commit to a branch and open a PR
> instead.

## Planning & design documents

Authoritative sources for this project live in the repo root:

- **`DECISIONS.md`** — settled design decisions (storage, AI surface, content types,
  search, tech stack, UI, auth/deployment) plus remaining implementation-time details.
- **`PLAN.md`** — the build plan: milestones for the MVP, fast-follows, and later phases.

Read these before proposing or making changes. They record decisions that were
deliberately made during the design discussion and should not be re-litigated without
discussing it first.