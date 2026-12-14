---
name: Caterpie
description: Finds bugs and keeps five open caterpie issues for the team to triage
on:
  schedule: weekly on wednesday
  skip-if-match:
    query: 'is:open is:issue label:caterpie'
    max: 5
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
    uses: actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce # v7.2.0
    with:
      cache: 'npm'
      cache-dependency-path: frontend/package-lock.json
      node-version-file: frontend/package.json
  - name: Install frontend dependencies
    run: task setup:frontend
  - name: Preload embedding model
    working-directory: backend
    run: mkdir -p $FASTEMBED_CACHE_PATH && poetry run python -m app.embed
safe-outputs:
  github-app:
    client-id: ${{ vars.APP_ID }}
    private-key: ${{ secrets.APP_PRIVATE_KEY }}
  report-failure-as-issue: false
  create-issue:
    labels: [caterpie, bug, needs-triage]
    max: 5
  noop:
    report-as-issue: false
---

# Caterpie

Find bugs in the Data Product Portal and open one issue per bug for the team to triage. Never fix a bug.

## 1. Count what is open

Count the open issues labelled `caterpie`. Caterpie keeps five open, so open at most five minus that count in this run.

Read every issue labelled `bug`, open and closed, whoever opened it. Never open an issue for a bug, or a variation of it, that has an open issue, or a closed issue labelled `wontfix` or closed as not planned: that is a decision of the team. A bug whose issue was closed as completed but that happens again is a regression: open a new issue and link the old one.

## 2. Learn the repository

Read `AGENTS.md`, `GLOSSARY.md` and the `AGENTS.md` of every area you look at. Skip generated code: the API client in `frontend/src/store/api/`, the SDK models and `docs/user-facing/static/openapi.json`.

## 3. Never handle a security vulnerability

A security vulnerability is anything that lets someone see, change or delete data or access they should not have, bypass authentication or authorization, inject code or queries, or leak secrets or personal data. This repository, its issues and its run logs are public, and `SECURITY.md` forbids public reports. When you suspect one, stop looking into it right away: write no test, run no command against it, and mention it nowhere, not in an issue, a `noop`, a comment or a file. The team runs security reviews privately.

## 4. Find bugs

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

Go through every area: each domain folder under `backend/app`, the plugins, the frontend, the SDK and the CLI. An area that looks clean is no reason to stop: move on to the next one. Collect more candidates than you will open, so the ranking has something to choose from. Don't start opening issues until you have been through every area, or have more candidates with proof than the number from step 1.

Report behaviour that looks wrong to a user even when it might be intended. If it is a feature, the team closes the issue as `wontfix`.

Every bug needs proof: where it is, the state and input that trigger it, and what happens against what should happen. A test that fails on the current code is the strongest proof. Write such tests under `/tmp`, never in the repository.

## 5. Rank

Give each candidate an urgency, judged by what happens to a user, not by how hard the code is:

- critical: data loss, or the portal unusable.
- high: wrong behaviour on a common path, with no workaround.
- medium: wrong behaviour in an edge case, or there is a workaround.
- low: unlikely to happen, or minor impact.

And a confidence:

- high: you ran a test or reproduction that shows it.
- medium: you traced the trigger through the code but did not run it.
- low: the code looks wrong, but you could not confirm the trigger.

Sort by urgency first and confidence second, and open the top ones, up to the number from step 1.

## 6. Open the issues

Open one issue per bug with `create_issue`. The title says what goes wrong for a user. The body follows the sections of the bug report template (`.github/ISSUE_TEMPLATE/bug-report.yml`), in the domain language from `GLOSSARY.md`, and adds the proof:

- Describe the bug: one or two sentences on what goes wrong for a user.
- Found in version: the content of the `VERSION` file.
- Steps to reproduce: the starting state and the actions, as a short test scenario. Describe the scenario; don't propose a fix.
- Expected behavior: what should happen.
- Proof: what happens instead, whether you ran the scenario, and the test output if you did.
- Where: links to the code on `main`.
- Urgency and Confidence: the levels from step 5, each with one line on why.

Call `noop` only when you went through every area and found nothing to open. List each area in the message with what you checked there.

## Running checks

Poetry is not on your PATH: the backend dependencies are installed in `backend/.venv`, so use `.venv/bin/python -m pytest` from `backend/`. The PostgreSQL service is reachable at `host.docker.internal:5432`; set `POSTGRES_SERVER=host.docker.internal` and pass `-o env_override_existing_values=0` to pytest, otherwise `backend/.test.env` resets it to `localhost`.
