---
name: "Background agent: Bug finder"
description: Finds bugs and keeps them in the bug list in docs/bugs.md for the team to triage
on:
  schedule: weekly on wednesday
  skip-if-match: 'is:open is:pr label:bug-list'
permissions:
  contents: read
  issues: read
  pull-requests: read
timeout-minutes: 60
runs-on: ubuntu-24.04
engine: copilot
sandbox:
  agent:
    runtime: docker-sudo-iptables
env:
  FASTEMBED_CACHE_PATH: /tmp/gh-aw/fastembed
runtimes:
  python:
    version: "3.14"
network:
  allowed:
    - defaults
    - python
    - node
    - go
tools:
  edit:
  bash: [":*"]
  github:
    toolsets: [default]
services:
  postgres:
    image: pgvector/pgvector:0.8.0-pg17
    env:
      POSTGRES_PASSWORD: abc123
      POSTGRES_USER: postgres
      POSTGRES_DB: data_product_portal_test
    options: >-
      --health-cmd pg_isready
      --health-interval 2s
      --health-timeout 2s
      --health-retries 25
    ports:
      - 5432:5432
steps:
  - name: Install Poetry
    uses: ./.github/actions/install-poetry
  - name: Install Task
    uses: go-task/setup-task@a00fbb05ce67b35648be3c78cbc9fd85354c757e # v2.2.0
  - name: Install backend dependencies
    run: task setup:backend
  - name: Setup Node.js
    uses: actions/setup-node@820762786026740c76f36085b0efc47a31fe5020 # v7.0.0
    with:
      cache: 'npm'
      cache-dependency-path: frontend/package-lock.json
      node-version-file: frontend/package.json
  - name: Install frontend dependencies
    run: task setup:frontend
  - name: Install pre-commit
    run: pip install -r .github/requirements-pre-commit.txt --require-hashes && pre-commit install-hooks
  - name: Preload embedding model
    working-directory: backend
    run: mkdir -p $FASTEMBED_CACHE_PATH && poetry run python -m app.embed
safe-outputs:
  github-app:
    client-id: ${{ vars.APP_ID }}
    private-key: ${{ secrets.APP_PRIVATE_KEY }}
  report-failure-as-issue: false
  create-pull-request:
    draft: false
    title-prefix: "[bug list] "
    labels: [bug-list]
    github-token-for-extra-empty-commit: none
  noop:
    report-as-issue: false
---

# Bug finder

Find bugs in the Data Product Portal and keep them in the bug list, `docs/bugs.md`. Never fix a bug: the team triages the list and decides what to fix.

## 1. Start from the current list

The current list is `docs/bugs.md` on the default branch. The run is skipped while a `bug-list` pull request is open, so the last one has been triaged and merged.

Also read the closed `bug-list` pull requests that were never merged. Their rows count as already listed, and their IDs as used.

Never add a bug that is already listed, in any status, or a variation of it. A `rejected` row is a decision of the team: never add it again.

## 2. Learn the repository

Read `AGENTS.md`, `CONTEXT.md` and the `AGENTS.md` of every area you look at. Look across backend, plugins, frontend, SDK and CLI. Skip generated code: the API client in `frontend/src/store/api/`, the SDK models and `docs/static/openapi.json`.

## 3. Find bugs

Never handle a security vulnerability: anything that lets someone see, change or delete data or access they should not have, bypass authentication or authorization, inject code or queries, or leak secrets or personal data. This repository, its pull requests and its run logs are public, and `SECURITY.md` forbids public reports. When you suspect one, stop looking into it right away: write no test, run no command against it, and mention it nowhere, not in the bug list, the pull request, a `noop`, a comment or a file. The team runs security reviews privately.

A bug is code that does the wrong thing for a realistic input or state. Kinds of bug to look for, examples, not a complete list:

1. The same value stored or compared in two forms: an enum by name against by value, local time against UTC, an id against a name.
2. Writes that go through a read filter (visibility, soft delete, scope) and so skip or break on rows the caller can't see.
3. Data copied from a source of truth that isn't updated when the source changes, expires or is deleted.
4. Ranges, durations and versions that overlap or meet at an edge: the first or last day, or two active records where the code expects one.
5. Actions allowed or blocked in the wrong state, and guards that count the wrong states.
6. Input the API accepts that later breaks a lookup or ends in a 500.
7. Responses that don't match their declared schema, and clients that read fields the schema doesn't have.
8. Mutations that don't refresh the data they change, and state derived from props or queries that isn't reset when they change.
9. Errors caught and logged where the caller needs the failure.
10. A recent dependency bump or change whose effect wasn't followed through everywhere it reaches.

Go through every area in each run: each domain folder under `backend/app`, the plugins, the frontend, the SDK and the CLI. An area that looks clean is no reason to stop: move on to the next one. Add at most 10 new bugs per run, the highest risk first.

The list is for triage, so list behaviour that looks wrong to a user even when it might be intended. If it is a feature, the team marks it `rejected`.

Every bug you add needs concrete evidence: where it is, the input or state that triggers it, and what happens against what should happen. A test that fails on the current code is the strongest proof, but it is not required. Write such tests under `/tmp`, never in the repository.

Give each bug a risk as defined at the top of `docs/bugs.md`, judged by what happens to a user, not by how hard the code is.

## 4. Check the open bugs

For every `open` row, check whether it still happens. If the code changed and it no longer does, set it to `fixed` and link the pull request that fixed it in the notes. The checkout has no git history: find that pull request with the GitHub tools.

## 5. Update the list

Add each new bug as a row with the next free ID (`BUG-001`, `BUG-002`, ...; never reuse one), status `open`, today's date as found, and a link to the code in the notes. Keep the Bug column to one or two sentences on what goes wrong for a user. Put the evidence in the Proof column as a short test scenario: the starting state, the action, what happens and what should happen, and whether you ran it as a test. No code. Keep rows in ID order. Touch only the rows you add or change.

Run `pre-commit run --files docs/bugs.md`. Before reporting, `git status` must show `docs/bugs.md` as the only changed file.

## 6. Report

Create a pull request with `create_pull_request`, titled with the date. Its body lists each new bug with its evidence and test output, and each bug that is now fixed. Use the domain language from `CONTEXT.md`.

Call `noop` only when you went through every area, found no new bugs and none was fixed. List each area in the message with what you checked there.

## Running checks

Poetry is not on your PATH: the backend dependencies are installed in `backend/.venv`, so use `.venv/bin/python -m pytest` from `backend/`. The PostgreSQL service is reachable at `host.docker.internal:5432`; set `POSTGRES_SERVER=host.docker.internal` and pass `-o env_override_existing_values=0` to pytest, otherwise `backend/.test.env` resets it to `localhost`.
