# Casbin model

## Policy design explained

The design supports four levels of access:

1) Everyone: This is a special role definition with identifier '*'.
   If a permission is granted to this role, these actions are considered available to all users, and will be allowed.
2) Resource: A user receives a role within the scope of a resource (e.g. a Data Product, Output Port).
   Access will be granted if the role specifies the requested action.
   A role on a Data Product also covers its Output Ports (see Parent access).
3) Domain: A user receives a role within the scope of a domain.
   Access will be granted to all resources under this domain if the role specifies the requested action.
   A domain role holds only domain actions (see [ADR-0031](../../../../docs/adr/0031-domain-roles.md)).
4) Global: A user receives a role everywhere.
   Access will be granted to any resource if the role specifies the requested action.

Admins are not in Casbin: `Authorization(db).has_access` grants an elevated admin access after Casbin says no (see [ADR-0030](../../../../docs/adr/0030-admin-elevation-and-eligibility.md)), and the same goes for consumers reading an Output Port (see [ADR-0022](../../../../docs/adr/0022-data-product-visibility.md)).

## Example

We describe an example policy here that illustrates how the model can be used.
You can test this yourself by copying `rbac_model.conf`, the policy and requests to the [casbin editor](https://casbin.org/editor).

### Policy

The `p` lines define policies (meaning a single rule to evaluate).
The `g`, `g2` and `g3` lines define different role assignments.

```
p, role1, delete
p, role1, write
p, role1, update
p, role2, update
p, role2, delete
p, /role/data-product-reader, read
p, *, dance -- policy for everyone

g, alice, role1, product1 -- resource role assignment
g, bob, role1, product2 -- resource role assignment
g2, alice, role1, domain1 -- domain role assignment
g2, bob, role2, domain1 -- domain role assignment
g3, carol, role2 -- global role assignment
g, *, /role/data-product-reader, product3
```

### Requests

Some example requests with their outputs. A request is `sub, dom, obj, parent, act`.

```
alice, domain1, product1, *, write -- true, role1 can write product1
alice, domain1, product1, *, spoof -- false, role1 cannot spoof product1
bob, domain1, product1, *, delete -- true, role2 can delete in domain1
carol, foo, bar, *, update -- true, carol has role2 everywhere
carol, foo, bar, *, write -- false, role2 cannot write
john, foo, bar, *, dance -- true, everyone is allowed to dance
dave, domain1, product1, *, read -- false, dave has no role assigned
anyone, domain1, product3, *, read -- true, everyone can read product3
```

## Group access

A user can inherit a resource role through a group:

```
g, group1, role1, product4
g, john, group1, *
```

The first rule assigns `role1` to `group1` for `product4`.
The second rule makes `john` a member of `group1`, thus inheriting the role assigned to the group.

```
john, domain1, product4, *, update -- true
john, domain1, product2, *, update -- false
```

The wildcard allows access to all resources the group has a role assigned to, while
specific group-resource role assignments can be specified.
The backend matches the `*` with `key_match` on `g`; without it, as in the editor, the first request is false.
A member also gets `g3, john, group1` and `g2, john, group1, *`, so the group's global and domain roles apply too; the backend matches the `*` of `g2` with `key_match` as well.

## Hidden Data Product access

Hidden Data Products and Output Ports are read through the hidden read actions `HIDDEN__DATA_PRODUCT__READ` and `HIDDEN__OUTPUT_PORT__READ`.
Every Data Product role gets both, and every Output Port role gets the second, even when they are not set explicitly; they are hidden for users.
So any role on a Data Product or Output Port lets you read it.
Two built-in reader roles, `/role/data-product-reader` and `/role/output-port-reader`, hold just these actions, and a Data Product or Output Port that is visible to everyone gets the `g, *, <reader role>, <id>` wildcard to allow access to all users.

## Parent access

We support a parent model, where a Data Product role for example can give access to all Output Ports under it.
In the request the parent must be passed for Output Ports. This can ensure the Data Product role can give rights:

```
alice, domain2, port1, product1, update -- true, role1 on product1 covers its Output Ports
```

## Where the rules come from

The database is the source of truth; Casbin's rules are derived from it.

* `rules.py`: the kinds of rule (`Permission`, `ResourceRole`, `DomainRole`, `GlobalRole`) with the ptypes `rbac_model.conf` declares, the `*` its matchers give meaning (`EVERYONE`, `ANY_RESOURCE`, `ANY_DOMAIN`), the `RuleFilter` that selects rules, and `add_rules`, which writes rules to a Casbin model or the adapter.
* `sources.py`: one query per kind of data that stands for rules (roles, role assignments, group memberships, Data Products and Output Ports visible to everyone), and `INVALIDATES`: for each kind of row, the entity whose rules it stands for, like the Data Product of a Data Product role assignment. A group membership names its member, unless more than 50 memberships of one group change in one transaction; then it names the group, so the rewrite stays about three rules per member of the group instead of every rule of every changed member. `NAMED_IN` says which rule fields each entity's id fills. A role names only its permissions, plus those of the everyone role, which its rules name `*` (`NAMED_WITHOUT_ID`): a role that is still assigned can't be deleted (the foreign keys refuse it, and `RoleService.delete_role` answers 409), so its assignments never change with it. Importing `sources.py` fails when a table a rule query reads is missing from `INVALIDATES`.
* `sync.py`: `CasbinSync(db).invalidate(*rows)` flushes and marks the rules those rows stand for as stale; at commit they are recomputed from `sources.py`. They are replaced through Casbin's `sqlalchemy_adapter`, joined to the request's transaction, under one advisory lock; after the commit this replica's memory follows, and a rollback leaves the rules alone. A failure writing the rules fails the commit; a failure updating memory after it is only logged.
* `adapter.py`: `RuleAdapter`, Casbin's `sqlalchemy_adapter` taking `RuleFilter`s: `remove_rules` and `load_rules` send one query for each rule field the filters name, with all their values, and `add_policies` adds all rules in one session, so SQLAlchemy batches the inserts. A write naming thousands of rows therefore costs a few queries, not a few per row. It uses private helpers of `sqlalchemy_adapter` (`_session_scope`, `_save_policy_line`, `_db_class`, `_filtered`), so `pyproject.toml` pins it to 1.9.x and `tests/app/authorization/casbin/test_adapter.py` checks them.
  Why this way: writing the rules in the request's transaction makes them commit or roll back with the rows they stand for, so the table never grants what a rolled-back write added or misses what a committed one did. The lock makes concurrent writes on any replica recompute in commit order, so a write that commits later never overwrites newer rules with ones read before the other committed. Memory follows only after the commit, so no request on this replica sees a grant that may still roll back. Casbin's own write API (`add_policy` and the like with auto-save) can't do this: by default it writes through the adapter's own session, outside the request's transaction, and updates memory at once. See also [ADR-0022](../../../../docs/adr/0022-data-product-visibility.md).
* `enforcer.py`: this replica's Casbin enforcer and its cache. Its auto-save is off, so a rule added or removed through the enforcer changes only this replica's memory, never the table, and is gone at the next load. It reads the table through its own small connection pool, not the app's: it refreshes memory in `after_commit`, while the request still holds its connection, so on a shared pool committing requests could wait on each other for a second connection. `CasbinEnforcer` holds the watcher itself because `enforcer.set_watcher` would make Casbin notify it for every rule added or removed during `refresh()`.
* `watchers.py`: When `AUTHORIZER_AUTOLOAD_ENABLED` is on (the default), `watcher_from_settings()` returns a `PollingWatcher` that calls `CasbinEnforcer.reload()` every `AUTHORIZER_AUTOLOAD_INTERVAL` seconds to pick up other replicas' commits. Each reload takes the same lock as `refresh()` and replaces the `allows()` cache. When disabled, the factory returns `None`.

Code outside this package uses `CasbinSync` as `AuthorizationSync`, imported from `app/authorization/sync.py`, never from `sync.py` here. Apart from that, outside this package only `Authorization` imports `enforcer.py`, and only the Casbin tests and test helpers import `enforcer.py` and `sqlalchemy_adapter`. Ruff bans these imports everywhere else: the `casbin_rule` table is Casbin's storage, read and written only through its adapter.

## Adding a kind of rule

A new kind of rule needs:

* its ptype in `rbac_model.conf`, used by the matcher;
* a class with that ptype in `rules.py`, added to the `Rule` union;
* its queries in `SOURCES` in `sources.py`, each selecting columns labelled with the class's field names;
* in `INVALIDATES`, every model whose table those queries read, with the entity whose rules its rows stand for;
* in `NAMED_IN`, a `RuleField` for every field of the new kind that an entity's id fills. The import check only catches an entity missing from `NAMED_IN`, not a missing field: without the field, invalidating that entity leaves its rules of the new kind in place.

## Tests

After each test that rolls back, Casbin must hold exactly the rules `AuthorizationSync` builds from the database; `tests/conftest.py` fails the test otherwise. That holds when every write in the test invalidates the rows rules stand for (factories do this by inheriting `AuthorizationSyncedFactory`) and every kind of rule the test relies on is built in `sources.py`. A test that deliberately writes rules without the rows they stand for is marked `@pytest.mark.seeds_casbin` and writes them with `seed_rules` from `tests/session_util.py`.
