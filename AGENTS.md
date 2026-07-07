# Agent Instructions

## Working Style

- Start by checking the current branch and worktree state with `git status --short --branch`.
- Treat existing uncommitted changes as user work unless you made them in the current task.
- Keep edits scoped to the user's request and the part of GarageLens you are changing.
- Describe what changed and why when you finish.

## Branch Workflow

- Create or switch to a focused feature branch before making meaningful code changes.
- Use the `codex/` prefix for agent-created branches unless the user asks for another name.
- Name branches after the intended outcome, for example `codex/add-nhtsa-normalizer`.
- Do not mix unrelated work on one branch. If a new task appears, pause and create a new branch.
- Before changing branches, confirm the worktree is clean or intentionally stash/commit current work.

## Commit Practice

- Commit regularly at stable checkpoints instead of waiting for a large pile of changes.
- A good checkpoint is a small, coherent change that builds or tests on its own, such as:
  - adding one parser or data source
  - wiring one CLI command
  - adding tests for one behavior
  - updating one focused documentation area
- Run the relevant validation before each commit when practical.
- Keep commits scoped: do not bundle formatting, docs, tests, and feature work together unless they are part of the same small change.
- Use Conventional Commit messages, such as `feat(data): add recall parser` or `test(cli): cover inspect-data command`.
- Include a short commit body when the reason is not obvious from the subject.

## Validation

- Prefer local, reproducible checks.
- Use `make test` for the test suite.
- Use `make lint` before committing Python changes.
- Use `make format` only when formatting is part of the task or needed before a commit.
- For data-download changes, avoid requiring network access in tests; use fixtures or small deterministic samples.
- Report exactly which checks were run and whether any were skipped.

## Repo Notes

- GarageLens is local-first. Do not introduce hosted services, paid APIs, or network-dependent runtime behavior without explicit user approval.
- Public NHTSA downloads belong under `data/raw/nhtsa/`; generated manifests and artifacts belong under `data/artifacts/`.
- Keep generated data, large downloads, caches, and local environment files out of commits.
- Preserve citation-ready metadata and deterministic behavior in ingestion, normalization, retrieval, and evaluation code.
