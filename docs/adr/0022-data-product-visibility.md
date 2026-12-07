# Data product visibility

## Context and Problem Statement

We will add a `visibility` field to data products with two states: `discoverable` and `hidden`. Hidden data products should
only be visible to users with an approved role on the product, while discoverable data products should be visible to any
authenticated user.

Currently there is already such an implementation for Output Ports, however there are some holes in the implementation.
For example sub routers of output port like: contract, data quality etc do not check for visibility and thus can leak information on hidden output ports.

We do not want to repeat these mistakes.

We currently already use Casbin for authorization and resource-scoped role assignments. There is an opportunity to keep visibility
decisions in the same system instead of adding a separate application-side check that can drift from the RBAC model or be missed on nested routes.

This requirement applies not just to the data product detail route, but also to child resources under a product,
such as technical assets and services. We need the visibility decision to be centralized, auditable, and consistent across all product-scoped routes.

We also want to reuse this mechanism for Input Ports, and the list of consumers for Output Ports. Hidden Data Products to
which you do not have access should be redacted from the list. Only public information should be visible: ID, requester (so you know whom to talk to when reviewing), business reason etc.
Not the name of the Data Product, description ...
So we should be able to reuse the same mechanism, for these list calls. This will not be possible through endpoint
dependency checks, the service itself will have to do filtering and redaction based on the visibility of the product.


## Decision Drivers

* Align visibility enforcement with the existing Casbin authorization model
* Reuse the current data-product assignment flow instead of introducing a second access mechanism
* Keep discoverable products available to any authenticated user without per-user allowlisting
* Avoid route-by-route checks that are easy to miss on nested or derived routes
* Preserve the existing assignment approval and revocation flow for hidden products
* Keep the implementation predictable as product visibility changes over time
* The visibility enforcement should also be usable in certain list calls where we need to redact information, such as Input Ports list, or consumers of Output Ports

## Considered Options

* **Option 1: Application-layer visibility dependency** Application-side dependency on product routes that checks `visibility` and approved assignments directly
* **Option 2: Casbin resource-role visibility** Reuse approved data-product assignments for hidden products and add a wildcard public role for discoverable products
* **Option 3: ORM based visibility** Via the ORM we can ensure that only visibilit data products are returned in calls

## Decision Outcome

**Chosen option:** *Option 2: Casbin resource-role visibility* and **Option 3: ORM based visibility**. We will keep visibility
enforcement inside Casbin and reuse the existing data-product assignment flow for the restricted-user path.

The model is:

* Hidden products are authorized through the existing approved role-assignment path.
* Discoverable products are granted a `public_reader` resource role through a wildcard group entry for the product.
* The Casbin matcher is extended to allow public resource-role groupings such as `g("*", role, product_id)`.

The data product `visibility` field remains the source of truth, while Casbin remains the enforcement engine.
The application keeps Casbin and the database in sync when a product is created and when assignments are approved, denied, or revoked.

The reason for adding ORM based visibility is to reduce the change of mistakes.

The split between deciding and enforcing was later sharpened: see [The database decides, Casbin enforces routes](#the-database-decides-casbin-enforces-routes).

### Confirmation

This will be reflected in the application as follows:

* Add a data-product read action to the authorization enum.
* Keep the current approved data-product assignment flow as the mechanism for hidden-product access.
* Create a `public_reader` role and attach it to a product when `visibility == discoverable`.
* Use the existing resource-role model with a wildcard subject such as `g("*", public_reader_role_id, product_id)`.
* Update the Casbin matcher to allow wildcard public resource-role groupings during enforcement.
* Visibility is fixed at creation, so the Casbin grouping is created with the product and re-synced at startup.
* When assignments are approved or revoked, continue through the existing assignment sync logic for the assigned-user case.
* Enforce access at the route layer through the standard authorization flow without app-side visibility checks on each endpoint.

## Pros and Cons of the Options

### Option 1: Application-layer visibility dependency

* **Good, because** it is straightforward to implement and easy to reason about in code.
* **Good, because** can be easily reused to redact information in list calls, such as Input Ports list or Output Port consumers.
* **Neutral, because** it matches the product business rules directly and does not require Casbin synchronization.
* **Bad, because** it creates a second authorization mechanism that can drift from Casbin and is easy to omit on nested routes.
* **Bad, because** the rule becomes spread across route dependencies and service methods, which makes maintenance harder.
* **Bad, because** same risk as output port visibility, where some routes check for visibility and some don't, leading to potential information leaks.

### Option 2: Casbin resource-role visibility

* **Good, because** it keeps visibility decisions in the same authorization system as all other data-product access.
* **Good, because** it reuses the existing approved assignment flow for hidden products and avoids a second permission model.
* **Good, because** discoverable products are represented as a public resource role, which fits the existing Casbin grouping model.
* **Good, because** we can easily check if all routes have casbin enforcement through a test, instead of now where some routes have casbin enforcement and some don't.
* **Good, because** doesn't repeat the same security loopholes that where present in Output Port visibility.
* **Good, because** can be reused to redact information in list calls, such as Input Ports list or Output Port consumers.
* **Bad, because** the application must keep Casbin state synchronized with product visibility and assignment changes. If someone changes the DB directly, we will run into issues. But this is never recommended anyway, so this is not a big issue.
* **Bad, because** it introduces policy synchronization and thus requires careful handling when a product changes from hidden to discoverable or vice versa.
* **Bad, because** the matcher must support wildcard public groupings without breaking the existing RBAC semantics.

### Option 3: ORM based visibility

* **Good, because** you make it hard to abuse
* **Neutral, because** raw queries skip it, but we can reduce raw queries
* **Bad, because** it is hidden

## Implementation Notes

The implementation will use the existing data-product role assignment flow as the restricted-user path and add one public product role for discoverable products.

The notable changes are:

* Add `DATA_PRODUCT__READ` to the action enum.
* Add `public_reader` as a resource role with `DATA_PRODUCT__READ` permission.
* Update the Casbin matcher to allow `g("*", role, product_id)` for public reads.
* When a discoverable product is created, create the wildcard public grouping. Visibility cannot change afterwards.
* When a user is approved for a hidden product, the existing assignment flow already creates the user-specific group.
* When approved assignments are revoked or denied, the existing revoke logic removes the user-specific group.

This keeps authorization centralized and avoids a second visibility enforcement layer.

### Writes under the ORM filters

The ORM filters hide Hidden Data Products, their Technical Assets and Invite only Output Ports from every query made on behalf of a user, including the reads a write depends on. A configuration manager who is not an admin would otherwise fail to delete a tag that has association rows they cannot see, or count too few rows before refusing a delete. Therefore:

* The filters are for reads. A write or integrity check that must see every row, such as an "in use" count or a migration between Domains or Data Product types, uses `UNFILTERED`.
* The database cleans up association rows: every foreign key on an association table declares `ondelete` (cascade or refuse), and the relationship sets `passive_deletes`. Tests check both.
* A test runs every configuration `DELETE` and `PUT` route as a configuration manager and as an admin with Hidden Data Products and Invite only Output Ports present, and expects the same result.

We rejected skipping the filters for loads made while the ORM flushes: SQLAlchemy only exposes that state through a private attribute.

### The database decides, Casbin enforces routes

[ADR-0030](0030-admin-elevation-and-eligibility.md) supersedes the admin parts of this section: admin status is no longer copied into Casbin but decided by the database inside `has_access`.

We chose Casbin to decide visibility because every route check already went through it. A second permission system could drift from it or be forgotten on nested routes.

Adding ORM based visibility created that second system anyway. Lists were filtered in SQL, while routes and redaction asked Casbin, and nothing kept the two in line.
Admin status ([ADR-0008](0008-admin-toggle.md)) had the same split: the SQL filter checked the admin expiry, while routes checked Casbin's admin role.

A test comparing the two found they disagreed:

* Revoking admin removed the Casbin role but left the expiry set, so SQL still treated the user as admin.
* A restart removed temporary admins from Casbin, while SQL still treated them as admin.
* The system account only saw Hidden items because of a special case in the SQL filter.
* Rebuilding Casbin rules on behalf of a user read through that user's filter, so it removed access for other consumers the user could not see.

We therefore separate deciding from enforcing:

* The database decides. `app/database/visibility.py` is the only place that defines who sees a Data Product, Exploration, Technical Asset or Output Port; the ORM filter, search, the Input Ports of a Data Product and the redaction of consumers all use it, and `acting_as` is the only way to act as a user on a session. Redaction no longer asks Casbin, whose cache lagged revocations.
* Whether a user is an admin is decided by `app/authorization/admin/elevations.py`: a permanent, approved admin role assignment, or a temporary elevation whose expiry is in the future.
* Casbin is a copy of the database, used only to check routes. Changes to who can read a Data Product are written to the database first. As the transaction commits, `AuthorizationSync` (`app/authorization/sync.py`) replaces the Casbin rules of what the write changed with the rules the database stands for, in the same transaction and under one advisory lock, so Casbin table writes land in commit order and a failed write fails the request. After the commit the worker updates its own copy from the table; a rolled-back request leaves Casbin unchanged. When `AUTHORIZER_STARTUP_SYNC` is on, it rebuilds all rules from the database at startup, from the same queries and under the same lock.
* Code that rebuilds Casbin rules reads the database with `UNFILTERED`, so it sees every row and not only the rows the current user can see.
* Parity tests check, for every kind of user, that the database and Casbin give the same answer for Data Products and Output Ports.

Known gaps, where Casbin can still disagree with the database:

* Each worker keeps its own copy of the Casbin rules, so a change made on one worker reaches the others only when they next reload. With `AUTHORIZER_AUTOLOAD_ENABLED` off, they never reload, so they keep the old rules until they restart.
* If a worker fails to update its own copy after the commit, it is only logged, and that worker keeps the stale rule until it next reloads.
* A worker's periodic reload can read the table before a commit and finish after that worker's update, putting the old rule back until the next reload.
* Committing the outer transaction itself while a savepoint is still open (leaving a `with session.begin():` block, or calling `commit()` on that transaction) does not write its Casbin rules. This is logged, and the rules stay stale until the next rebuild. `session.commit()` releases the open savepoint first and does write them. No code commits the other way today.

### Consumer access is checked in the database

Members of a Consuming Data Product may read the Invite only Output Ports it consumes. Casbin used to store one rule per approved Input Port to allow this. Those rules went stale: when an Input Port expired, its rule stayed in Casbin until the next restart.

Casbin no longer stores these rules. `Authorization(db).has_access(...)` in `app/core/authz/authorization.py` now:

1. asks Casbin;
2. if Casbin says no and the user wants to read an Output Port, asks the database through `is_member_of_consuming_data_product` in `app/database/visibility.py`.

Every access check goes through `has_access`: route checks, the access check endpoint and services. Ruff bans importing `app/authorization/casbin/enforcer.py` and `sqlalchemy_adapter`, so code that asks Casbin directly or writes its rules has to opt out of the ban with `# noqa: TID251` or a per-file ignore in `backend/pyproject.toml`; only `Authorization`, the modules in `app/authorization/casbin` and the tests and test helpers of Casbin itself do.

The database is asked on every request, so revoked access ends right away, on every worker. Expired access ends when the daily expiry job marks the Input Port as expired. The known gaps above still apply to the rules Casbin does store.

### Domain roles stay in the Casbin model

The Casbin model keeps its domain roles (`g2` in `app/authorization/casbin/rbac_model.conf`) and the `dom` field of the access question, although nothing writes a `g2` rule yet. Domain Role Assignments are planned, and they will use them. Don't remove `g2` as unused.
