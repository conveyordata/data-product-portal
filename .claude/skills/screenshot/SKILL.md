---
name: screenshot
description: Screenshots portal pages from the running dev app, optionally next to the same pages on the base branch. Use before handing over a UI change, to check a layout yourself, or for the before/after screenshots of a PR description.
---

# Screenshot

Look at your own UI change before the user does. A side-by-side with the base branch catches regressions you did not mean to make, such as spacing that moved on a page you only touched indirectly.

## Steps

1. Make sure the dev app runs: frontend on `localhost:3000` and backend on `localhost:5050` with `OIDC_ENABLED=false`, so every page opens as the sample user John without a login. The frontend must run from the checkout that holds your change.
   - Check port 3000 before starting anything: `lsof -nP -iTCP:3000 -sTCP:LISTEN -t`, and the owner's folder with `lsof -a -p <pid> -d cwd`. A server from your checkout's `frontend/` that opens pages as John can be reused and left running; one from another checkout is the user's, so ask them. Starting while a server runs would still overwrite `public/config.js` and Vite's dependency cache under it.
   - When the port is free, start the frontend as a background command, `BROWSER=none npm --prefix frontend run dev -- --strictPort`, and stop it afterwards by stopping that background task, which ends Vite too. `--strictPort` makes Vite fail instead of moving to another port; `BROWSER=none` keeps it from opening a browser tab (`--open false` would open `/false`).
   - Start the backend the same way when port 5050 is free; see [Backend and data](#backend-and-data).
2. Run, from the repository, with `--compare` set to the PR's base (`gh pr view --json baseRefName`, or the parent branch of a stacked branch, otherwise `main`):

   ```bash
   .claude/skills/screenshot/screenshot.sh --compare <base> --width 1200 --width 1280 --width 1440 <out-dir> home studio marketplace
   ```

   - A page is a name (`home` is `/`, any other name is `/<name>`) or `name=/path?tab=...` for a deeper page, for example `announcements=/marketplace/<data-product-id>/datasets/<output-port-id>?tab=announcements`.
   - Without `--compare`, it only screenshots your version. With `--compare <ref>`, it also serves the frontend of `<ref>` on port 3001 against the same backend and writes `<name>.<ref>.png` next to `<name>.png`.
   - The viewport is 1440 wide by default. Each `--width <px>` replaces that default with the widths you list, written as `<name>-<width>.png`. Layout bugs show between 1200 (the app's minimum width) and 1440, so shoot a layout change at all three.
   - A page whose layout scrolls sideways (the document, `#root` or the page content area) prints `OVERFLOW <px>` after its file name. Tables that scroll inside themselves do not count.
   - Use your scratchpad as `<out-dir>`, never the repository.
   - Screenshots are full page, 1300 high. The first run downloads Playwright; if Chromium is missing, run `npx playwright@1.56.0 install chromium`.
3. Read every screenshot pair. Each difference must be one you intended; fix the others before you hand over.

Completion: every page your change can affect has been looked at next to the base, every difference is intended, and no page you changed prints `OVERFLOW`.

## States the URL cannot reach

For a popover, modal or hover state, write a short Playwright script in your scratchpad that opens the page and clicks to the state. Two gotchas:

- Use `exact: true` on role names: `getByRole('button', { name: 'Acknowledge' })` also matches "Acknowledge all".
- Clicks change the dev database (acknowledged notifications, deleted rows). Tell the user what you changed, or restore it, before they look at the app.

## Backend and data

- Start it in `backend/` as a background command: `env -u VIRTUAL_ENV poetry run python -m app.local_startup`. It runs with reload, so after a failed start the reloader still holds port 5050: stop the task and wait until the port is free before starting again.
- When the dev database fails to migrate, or the state you need means changing data, use a scratch database instead of the user's: `POSTGRES_DB=<scratch> env -u VIRTUAL_ENV poetry run python -m app.db_tool init --force sample_data.sql`, start the backend with the same `POSTGRES_DB`, and drop the database afterwards (`docker exec -i data-product-portal-postgresql-1 psql -U postgres -c 'drop database <scratch>'`).
- For a permission state, change `roles`, the `role_assignments_*` tables, or `group_memberships` with SQL in the scratch database, then restart the backend to rebuild Casbin rules after direct SQL changes. In the sample data John has no directly assigned global role, but inherits permission to become admin through the Platform admins group; remove that membership when capturing a state without admin eligibility. The Everyone role holds the actions every user has.
- With `--compare`, the backend must allow `http://localhost:3001`: start it with `CORS_ALLOWED_ORIGINS=http://localhost:3000,http://localhost:3001,http://localhost:5050`.
