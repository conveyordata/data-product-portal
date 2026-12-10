# ADR-0031 implementation: Domain Roles and Role Links

How [ADR-0031](../0031-domain-roles.md) maps onto the code as it is when the ADR is written. The ADR holds the decision; this file holds the mechanics and the follow-up stories, and is retired once they are implemented.

## Create check

The create check needs no change to the Casbin matcher: `p.sub == "*"` and `g3` already ignore the domain.
It needs a new `DomainResolver` whose domain is the resolved id itself: the existing resolvers look up `model.domain_id` of the object and fall back to `*`, where domain roles never match.

The endpoint that changes a Data Product's domain checks its two permissions as two `Authorization.enforce` dependencies; the second resolves the domain from the request body.

## UI gates

The create form lists only the Domains where the user may create, through a filter on the domain list endpoint (`GET /domains?action=...`).
Every UI gate that checks the create permission without a domain uses the same filter and shows its create button when the list is not empty: the create form and the Data Products and Output Ports tabs in Product Studio.
The Exploration create flows (the new-exploration form in the cart and the Explorations tab) do the same with `DOMAIN__CREATE_EXPLORATION`.
A check with domain `*` passes only for Everyone and global roles, so without this, users who may create only through a domain role would see no create button.

## Access checks from the UI

`/authz/access`, which the UI uses to show or hide actions, resolves the domain from the resource on the server, as it already does for the parent, instead of taking the domain from the client.
Today it uses domain `*` when the client sends none, which almost every UI check does, so inherited access would never show; and a client-supplied domain could claim a role from another Domain.

## Visibility

Every Data Product query, single reads such as `GET /data_products/{id}` as well as lists and search, goes through the SQL visibility filter (`_member` in `database/visibility.py`), which today only reads direct assignments. It is extended with domain assignments of roles that link to a Data Product role, so their holders can open and list the hidden products in their Domain; Casbin links alone are not enough.
`_member` is also used by `_consumes`, which is how a holder of a linked domain role sees the Invite only Output Ports that products in their Domain consume.

## Roles that mix scopes

Today a Data Product role can hold Output Port permissions, which the `parent` matcher (`g(r.sub, p.sub, r.parent)`) applies to the product's Output Ports.
Custom roles may do this, and so do the built-in ones: `Role.validate_permissions` adds `HIDDEN__OUTPUT_PORT__READ` to every Data Product role, and the Data Product Owner holds `OUTPUT_PORT__UPDATE_QUERY_STATS`.

## Casbin

Links are role-to-role grouping rules in the wildcard domain, so the matcher in `rbac_model.conf` stays unchanged:

```
g2, domain_lead, domain_steward, *     -- Domain Lead implies Domain Steward in every domain
g,  domain_steward, port_steward, *    -- Domain Steward on a product implies Port Steward on its Output Ports (through r.parent)
g2, domain_steward, port_steward, *    -- lets the chain Domain Lead -> Domain Steward -> Port Steward continue for domain assignments
g2, member, group, *                    -- group members inherit the group's domain roles
```

The enforcer registers `key_match` as the domain matching function for `g2`, as it already does for `g`, so a rule in domain `*` applies in every domain.
Domain Lead held on Finance then grants Domain Steward's permissions on every Data Product in Finance through the existing `g2(r.sub, p.sub, r.dom)` term, and Port Steward's permissions on every Output Port in Finance because Output Port checks resolve the same domain.
Domain Steward held on Invoices grants Port Steward's permissions on the Output Ports of Invoices through the existing `g(r.sub, p.sub, r.parent)` term.
Because a role holds only permissions of its own scope, the wildcard links grant nothing outside the resources the upper role is assigned to.

Removing a link, or deleting its source role, clears the link rules in both `g` and `g2`.

Casbin's rules are built only from the queries in `SOURCES` (`app/authorization/casbin/sources.py`), so domain assignments, link rules and `g2` membership rules need a `g2` rule type and queries there, following [Adding a kind of rule](../../../backend/app/authorization/casbin/README.md#adding-a-kind-of-rule). Otherwise every rebuild removes them.
Every write that creates or deletes domain role assignments or links passes its rows to `AuthorizationSync(db).invalidate`; group membership writes already do, and their `g2` rules follow once `NAMED_IN` names the `g2` fields that a member's and a group's id fill.

## Stories

1. Domain role assignments: table, API, Casbin `g2` rules built in `SOURCES` and invalidated on every change, `domain_role_assignment.event`, and `g2` membership rules so group members inherit domain roles.
2. A separate endpoint to change a Data Product's domain, checked on the product and on the target domain; `domain_id` removed from `DataProductUpdate`, the edit form, SDK and CLI. Ships before or with story 3: until then `PUT /data_products/{id}` moves a product into any Domain with only `DATA_PRODUCT__UPDATE_PROPERTIES`, bypassing the per-Domain restriction.
3. `DOMAIN__CREATE_DATA_PRODUCT` and `DOMAIN__CREATE_EXPLORATION`: migration from the `GLOBAL__*` actions (including `backend/sample_data.sql` and `demo/*/portal_seed.sql`), the `DomainResolver`, and the create checks against the target domain.
4. Role links: model, link rules built in `SOURCES` and invalidated on every change, `g2` domain matching, `/authz/access` resolving the domain from the resource, the seed files, the SQL visibility filter, notification recipients (`users_with_authz_action` for Data Products and Output Ports, `NotificationService._data_product_member_ids`) including holders of linked domain roles, no links to Owner roles, no deleting a link target, the new `role.event`, the migration of roles that mix scopes together with a review of the Output Port roles, and the `CONTEXT.md` update: Domain role and Role link added, Member and Invite only changed.
5. Domain roles UI: assignments on the Domain page; on the Roles page a Domain tab with the domain actions, `DOMAIN__CREATE_*` in the Global table instead of the `GLOBAL__CREATE_*` actions, Output Port permissions removed from the Data Product table, and links; inherited roles with their source on products and Output Ports. Needs mockups.
6. Create buttons and forms: Domains filtered by permission, in the Data Product create form, the Product Studio tabs and the Exploration create flows. Needs mockups.
7. Demo: the `demo/basic` Provisioner creates and removes a Postgres schema per Domain from `domain.event`.
8. Docs: domain roles, role links, and the recipe to restrict creation per Domain.
