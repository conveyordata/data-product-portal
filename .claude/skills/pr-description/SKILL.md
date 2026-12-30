---
name: pr-description
description: Writes pull request descriptions focused on the big picture - why the change is needed, what users notice, whether it is reversible, a visual of the change, and UI screenshots. Use when creating a PR, writing a PR description, or summarizing a branch for reviewers.
---

# PR description

Explain to a reviewer who has not seen the code why the change is needed. The diff already shows what changed, so leave out file-by-file and line-level walkthroughs.

## Gather

1. Find the base: `gh pr view --json baseRefName` if the PR exists, otherwise the parent branch of a stacked branch, otherwise `main`. Then `git log <base>..HEAD` and `git diff <base>...HEAD --stat` to see what the branch does.
2. Read the diff only as far as needed to understand the functional change.
3. Look for a linked issue or the notion page provided, you can ask the user for that or ADR (`docs/adr/`) for the context. If none of them says why the change is needed, ask the user; don't guess a reason.

## Structure

```markdown
## Why
<The problem, and why this approach: the choices a reviewer would question, with their reasons. Link the issue or ADR if there is one.>

## What users notice
<Only what a user, operator or integrator notices after merge. 1-3 bullets, in the domain language from GLOSSARY.md.>

## One-way or two-way door
<Two-way door: easy to revert (UI, behaviour behind existing APIs).
One-way door: hard to undo (database migrations that drop or reshape data, public API or SDK contract changes, data written in a new format).
State which, and for a one-way door say what makes it hard to reverse.>

## Visual
<One diagram of the change, see below.>

## Screenshots
<Only when the UI changed, see below.>

## Checklist
<Copy the items from .github/PULL_REQUEST_TEMPLATE.md.>
```

Drop a section only when it truly has nothing to say (What users notice for a refactor, Screenshots for a backend-only PR). Keep the whole description short enough to read in a minute.

## Visual

Follow the formats in `.claude/skills/show-me/SKILL.md` and pick the single smallest one that shows the change: a Mermaid sequence or flow diagram for new interactions, a `diff`-style component, call or file tree for structural changes, a state diagram for lifecycle changes. Keep it big picture, use real names, and leave out anything that does not help the reviewer understand the change. GitHub renders Mermaid in PR descriptions; do not produce an HTML file.

## Screenshots

If the PR touches `frontend/` in a way the user can see, add screenshots, ideally before (on the base) and after (on the branch) side by side:

```markdown
| Before | After |
| --- | --- |
| <screenshot> | <screenshot> |
```

If you can run the app, capture them with the `screenshot` skill (`--compare <base>`). Otherwise leave `<!-- TODO: screenshot of ... -->` placeholders naming the exact page and state to capture, and tell the author they still need to add them.

Once the PR exists, upload them with `gh pr edit <n> --body-file body.md --attach ./before.png --attach ./after.png` (gh 2.106 or later): write `![alt](./before.png)` in `body.md`, with paths relative to that file, and gh replaces each with the uploaded image's URL.
