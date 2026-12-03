# Admin elevation is decided at request time; eligibility is a privileged permission

**Status:** Accepted

Supersedes the Confirmation section of [ADR-0008](0008-admin-toggle.md) and the admin parts of "The database decides, Casbin enforces routes" in [ADR-0022](0022-data-product-visibility.md).

## Context and Problem Statement

[ADR-0008](0008-admin-toggle.md) lets users elevate themselves to admin for a limited time. The implementation stores admin status in two shapes:

* A permanent admin is an approved global role assignment of the Admin role (`ADMIN_UUID`). Only the system account should hold one.
* A temporary admin is a user with `users.admin_expiry` in the future. Who may elevate is the boolean `users.can_become_admin`.

`app/authorization/role_assignments/global_/admin.py` unions the two for SQL readers (visibility, approvers, notifications). Route checks ask Casbin, which holds a copy of every admin as `g3 <id> *`. Every write must call `sync_admin_role` after a flush, and a background task strips expired admins from Casbin every 60 seconds.

This shape has caused these problems:

* Casbin and the database disagree after an elevation expires, until the background task runs and every worker reloads (up to about two minutes). If the task fails, the elevation never ends in Casbin.
* A group holding the Admin role makes its members admin in Casbin, while `admin.py` does not look through group membership. Routes let those members through; visibility, approvers and notifications treat them as regular users.
* Eligibility cannot be given to a group or a role, does not show in the Roles UI, and is guarded by the unrelated `GLOBAL__CREATE_USER`. A customer needs a group whose members may become admin.
* `ADMIN_UUID` and the `"*"` admin rule are special-cased in about eight places.
* `create_assignment` refused the Admin role, but changing an existing assignment to `"admin"` or approving a pending Admin assignment did not, so anyone with `GLOBAL__CREATE_USER` could still make an identity a permanent admin.
* `become_admin` accepted any future expiry. The 10-minute limit only existed in the frontend.

The assignment loophole and the missing expiry cap are fixed in the same release, ahead of this redesign.

## Decision Drivers

* One source of truth for "is this user admin right now", used by routes and SQL readers alike.
* An elevation ends at its expiry on every worker, without a background task.
* Eligibility can be granted to a group.
* Holding a management permission (roles, assignments, groups) must not be enough to make yourself eligible.
* Elevation stays temporary, in the Portal and audited as the user, as ADR-0008 decided.
* Operators can recover admin access when nobody is eligible.

## Considered Options

Where admin status lives:

* **Option 1: Keep a Casbin copy, confirmed against the database on use** — one admin table; `has_access` confirms the `g3 <id> *` rule against it before honouring it.
* **Option 2: Admin grants stored in Casbin's rule table** — a `p2 = sub, until` policy read by a custom matcher function and by SQL on the same table.
* **Option 3: Decide admin at request time in the database** — no admin rule in Casbin; `has_access` asks the database after Casbin denies.

How eligibility is expressed:

* **Option A: Per-user flag** — keep `users.can_become_admin`.
* **Option B: Flag on identities** — users and groups can carry the flag.
* **Option C: Permission on global roles, with privileged-role protection** — `GLOBAL__BECOME_ADMIN` carried by roles, reaching users directly or through groups; changes that affect it need an elevated admin.
* **Option D: One designated admins group** — a setting names the group whose members may elevate.

## Decision Outcome

**Chosen options:** *Option 3: Decide admin at request time in the database* and *Option C: Permission on global roles, with privileged-role protection*.

Admin status has a clock in it. A copy of it in Casbin drifts unless something keeps syncing it, so the copy is removed instead of guarded. Eligibility rarely changes and has no clock, so it fits Casbin's role model, which already passes a group's global role on to its members. Requiring an elevated admin for every change that affects eligibility stops management permissions from becoming a path to admin.

### Confirmation

Elevation:

* A new table `admin_elevations (id, user_id, started_at, expiry, revoked_at)` is the only record of admin status. `user_id` references `users.id` with `ON DELETE CASCADE`, so only a user can be admin. A group's global role can make its members eligible, but each member elevates on their own; the group itself is never admin, and neither is a machine user.
* An elevation is active when `revoked_at` is null and `expiry` is null or in the future. In production only the system account holds a row without `expiry`; the demo seeds also give one to John so demos keep a permanent admin. API-key calls log in as the system account and stay admin.
* Rows are never updated except to set `revoked_at`. Extending an elevation revokes the active row and inserts a new one, so the table is the history of elevations. What a user did while admin stays in `events`.
* Every elevation lasts at most one hour: `AdminElevations.start` rejects an expiry more than 1 hour away, whoever starts it.
* `Authorization.has_access` asks Casbin first. If Casbin denies, it asks `AdminElevations` (`app/authorization/admin/elevations.py`) whether the user is admin, then falls back to the existing consumer-access check. The answer is remembered on the request's database session and forgotten when `AdminElevations` starts or revokes an elevation, and at the end of the transaction. Writes that bypass it are not seen until the transaction ends. `AdminElevations` owns the elevation rows and their rules: reading the current elevation, starting one (at most one hour) and revoking. `AdminService` (`app/authorization/admin/service.py`) holds recovery and the eligibility guard.
* `g3(r.sub, "*")` is removed from `rbac_model.conf`, together with `sync_admin_role`, the `assign/revoke/has_admin_role` policies, the expiry background task, the frontend's revoke loop and the `users.admin_expiry` column. Running elevations are not carried over: whoever is admin during the upgrade becomes admin again afterwards. Users who still held the Admin role, directly or through a group, become eligible to elevate instead.
* Losing eligibility does not revoke a running elevation; it lasts at most one hour. Users cannot revoke another user's elevation.
* `/authz/admin` is the user's own admin elevation: `GET` returns `elevation` (`none`, `temporary` or `permanent`) and `expiry`, `POST` becomes admin and `DELETE` revokes. All three live in `app/authorization/admin/router.py`.

Eligibility:

* A new action `GLOBAL__BECOME_ADMIN` (116) guards `POST /authz/admin`, enforced at the route like any other permission. It reaches a user through their direct global role or a group's global role. Only global roles may carry it. `has_access` skips its admin fallback for this action, so being admin never makes a user eligible and an elevated user without the permission cannot keep renewing.
* A role that carries `GLOBAL__BECOME_ADMIN` is a privileged role. These writes require the actor to be an elevated admin, checked in the database:
  * creating, editing or deleting a privileged role, and adding or removing `GLOBAL__BECOME_ADMIN` on any role, the Everyone role included;
  * creating, changing, deciding or deleting an assignment of a privileged role;
  * changing the members of, or deleting, a group that holds a privileged role.

  Every write to roles, global role assignments or group members takes a transaction-scoped advisory lock before the check, so concurrent writes on any replica run one after the other and the check sees what the other committed.

  Deleting a user or machine user is not guarded: it only takes access away, and offboarding must not need an admin.

  The check returns what the write needs, and only for the target it checked: a `GrantedRow` that holds the role or assignment (the new one passed to the check, or the existing one reloaded after the lock) and its add, save and delete (add and save check the row's permissions or role again, so the check covers what is written), or a `GroupGrant` that holds member changes and group deletion for the checked groups only. Only `AdminService` builds them; Ruff bans importing them elsewhere. A write through the raw database session bypasses this and is left to review.
* The frontend shows privileged roles, and assignments of them, read-only to non-admins. It has no screens yet that change group members.
* The Admin role stays, keeping its name and id, but becomes an ordinary custom role carrying `GLOBAL__BECOME_ADMIN`: holding it makes you eligible, not admin. Because an identity holds at most one global role, the migration gives it to a group "Platform admins" (an existing group with external id `portal-platform-admins` is reused and its global role replaced) and adds every user with `can_become_admin` or the Admin role, directly or through a group, so nobody loses their own global role. It then removes the other Admin role assignments, drops `users.can_become_admin`, and deletes `Prototype.ADMIN`, the `"admin"` role-id alias and every branch that checks for them. `PUT /users/set_can_become_admin` is removed.
* There is no rule that at least one user stays eligible. Recovery goes through the system account or `python -m app.db_tool recover-admin <email>`. That command makes a user admin for one hour, refuses unknown emails, and writes an event; it changes no role, assignment or group, so the recovered admin repairs who may become admin through the guarded API, under their own name. It needs shell access to the backend container, which already gives database access, so it grants nothing new. It must never be reachable over the network.

ADR-0022 is amended: Casbin enforces role permissions; time- or state-dependent grants (consumer access and admin elevation) are decided by the database inside `has_access`. ADR-0022 also says Casbin rebuilds all its rules from the database when it reloads. It does not: autoload re-reads the Casbin table, and `CasbinSync.rebuild` runs only at startup and after seeding.

Breaking changes: the `User` responses lose `can_become_admin` and `admin_expiry`, `set_can_become_admin` is removed, role assignments no longer accept `"admin"`, `GET /authz/admin` returns `elevation` and `expiry` instead of `is_admin` and `time`, and becoming admin and revoking move from `/authz/role_assignments/global/become_admin` and `/revoke_admin` to `POST` and `DELETE /authz/admin`. The generated frontend client, SDK and CLI change with them.

## Pros and Cons of the Options

### Option 1: Keep a Casbin copy, confirmed against the database on use

* **Good, because** only identities holding the admin rule pay a database lookup.
* **Bad, because** two writers still hold one fact, and `sync_admin_role` survives.
* **Bad, because** a check that runs between flush and commit can revoke a fresh grant.
* **Bad, because** the system account pays a lookup on every API-key call.

### Option 2: Admin grants stored in Casbin's rule table

* **Good, because** one store answers both the matcher and SQL, and a custom matcher function keeps expiry after a reload.
* **Bad, because** the rule table becomes partly authoritative while the code treats it as a cache: `replace_all` ends in `save_policy()`, which deletes and rewrites the table.
* **Bad, because** the matcher function reads the enforcer's private model, and cached decisions can allow a route up to 30 seconds past expiry.
* **Neutral, because** Casbin's own time-bound role links were probed and fail open after a policy reload, so they are not an alternative.

### Option 3: Decide admin at request time in the database

* **Good, because** there is no copy to sync: no background task, no drift, no special admin branches in assignment code.
* **Good, because** one predicate in `app/authorization/admin/elevations.py` answers routes, SQL visibility and the UI.
* **Good, because** it extends the existing consumer-access precedent inside `has_access`.
* **Bad, because** a request that Casbin denies costs one indexed query, once per request.
* **Bad, because** any future code that calls `CasbinPolicies().allows` directly would not see admins.

### Option A: Per-user flag

* **Good, because** it has one writer, and a last-eligible-user check stays trivial.
* **Bad, because** it cannot be granted to a group, which a customer requires.

### Option B: Flag on identities

* **Good, because** groups can carry it without involving Casbin.
* **Bad, because** it adds a second authorization concept next to roles that the Roles UI does not show.

### Option C: Permission on global roles, with privileged-role protection

* **Good, because** it reuses roles, groups and Casbin's group inheritance, and shows in the Roles UI.
* **Good, because** non-admins cannot make themselves eligible, including through groups or the Everyone role.
* **Bad, because** a removal of eligibility reaches other workers only after their next Casbin reload (roughly 30 to 60 seconds); in that window the user can still elevate.
* **Bad, because** the migration must create a group to hold the Admin role, since an identity holds only one global role.

### Option D: One designated admins group

* **Good, because** it is the simplest way to support a group.
* **Bad, because** it supports exactly one group, configured outside the data model.
