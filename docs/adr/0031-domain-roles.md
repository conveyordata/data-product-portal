# Domain Roles and Role Links

**Status:** Proposed

## Context and Problem Statement

A Domain groups Data Products and Explorations, but in Portal it is little more than a name and an attribute on a Data Product.
Who may create a Data Product is a global decision: `POST /data_products` checks `GLOBAL__CREATE_DATAPRODUCT` with no domain, and the Everyone role holds that permission by default.
Explorations work the same way with `GLOBAL__CREATE_EXPLORATION`.
There is no way to control who can create Data Products in a Domain. That permission belongs at domain level: a Domain owns a set of Data Products and needs working RBAC.

The authorization model already has an unused domain level.
The Casbin model defines `g2 = user, role, domain` and checks `g2(r.sub, p.sub, r.dom)`, roles have `Scope.DOMAIN`, and every Data Product and Output Port check already resolves the domain from `data_product.domain_id`.
What is missing is everything around it: there is no domain role assignment table, API or UI, nothing calls `CasbinPolicies.assign_domain_role`, and no permission is scoped to a domain.
Group membership is stored as a `g` rule, so a domain role given to a group would not reach its members today.

This ADR decides how domain roles work, how "who can create a Data Product in a Domain" is determined, and how roles at the domain, Data Product and Output Port level relate to each other.
Wider domain work (glossary, metrics, ontology, goals, budgets, domain lifecycle, links to business units) is out of scope.

## Decision Drivers

* Let an organisation restrict Data Product and Exploration creation per Domain.
* Let organisations that do not want domain-level control keep the global model, without migration effort.
* Least privilege and no bypass: every way to put a Data Product in a Domain (API, CLI, SDK, Explorations, changing a product's domain) must pass the same check, except the Domain migration behind `GLOBAL__UPDATE_CONFIGURATION`.
* Make the Domain an organisational unit that grants access to its Data Products, so a team managing a Domain does not have to be added to every product.
* One way to get permissions on a lower level, so "why do I have this access?" stays answerable.
* Reuse the existing role, assignment, event and Casbin patterns instead of a parallel mechanism.

## Considered Options

The ADR combines four decisions. Each lists its options.

### A. Domain roles

* **Option A1: Reuse the existing domain scope**: add domain role assignments next to Data Product and Output Port role assignments, with admin-defined `Scope.DOMAIN` roles and Casbin `g2`.
* **Option A2: Fixed domain roles**: rework the scope into a few hard-coded roles such as Domain Owner and Domain Member.
* **Option A3: Replace with a per-domain allow-list**: store a list of identities allowed to create Data Products on the Domain, outside RBAC.

### B. Create permission

* **Option B1: Domain only**: replace the global create permission by a domain permission. Every organisation must assign domain roles.
* **Option B2: Global or domain, one action**: one action, `DOMAIN__CREATE_DATA_PRODUCT`, checked against the target domain. A global role (including Everyone) holding it allows creation in every Domain; a domain role holding it allows creation in that Domain.
* **Option B3: Open or restricted Domains**: a per-domain flag that decides whether Everyone may create there.

### C. Inheritance from Domain to Data Product to Output Port

* **Option C1: Mixed permissions**: a role may hold permissions of lower scopes (a domain role holding `DATA_PRODUCT__*` actions), which Casbin already applies to every product in the Domain.
* **Option C2: Role links**: a role holds only permissions of its own scope. A role definition can link to one role one level below; holding the upper role implies the linked role on every child resource.

### D. Ownership through links

* **Option D1: Owners are direct assignments only**: the Owner role cannot be a link target.
* **Option D2: Inherited Owners always count** as owners for every owner rule.
* **Option D3: A per-link "counts as ownership" flag**.
* **Option D4: The linked role decides**: linking to Owner makes people owners, linking to another role gives permissions only.

## Decision Outcome

**Chosen options:** *Option A1: Reuse the existing domain scope*, *Option B2: Global or domain, one action*, *Option C2: Role links* and *Option D1: Owners are direct assignments only*.

### Domain roles

Domains become a role scope like Data Products and Output Ports.
Admins define `Scope.DOMAIN` roles on the Roles page, and a `DomainRoleAssignment` mirrors `DataProductRoleAssignment`.
Domain roles can be assigned to users, groups and machine users ([ADR-0023](./0023-external-identities-group-based-auth.md)); group members inherit them like any other role.
Admins and holders of `DOMAIN__CREATE_USER`, `DOMAIN__UPDATE_USER` and `DOMAIN__DELETE_USER` on the Domain assign them. Requesting a domain role is not part of this decision.

New domain actions:

* `DOMAIN__CREATE_DATA_PRODUCT`
* `DOMAIN__CREATE_EXPLORATION`
* `DOMAIN__CREATE_USER`, `DOMAIN__UPDATE_USER`, `DOMAIN__DELETE_USER`, mirroring `DATA_PRODUCT__*_USER`, to manage domain role assignments

There is a built-in domain Owner role holding all five.
Like the other Owner roles it can only be given to users, and it links to no Data Product role. Nobody receives it automatically when a Domain is created, because Domains are created by holders of `GLOBAL__UPDATE_CONFIGURATION`, not by the team that will use them.
Editing and deleting the Domain itself stays behind `GLOBAL__UPDATE_CONFIGURATION`, as today.
Deleting a Domain removes its role assignments and emits a delete event for each.

### Who can create a Data Product in a Domain

Creating a Data Product checks `DOMAIN__CREATE_DATA_PRODUCT` against the domain in the request body.
The check passes when the user holds the action through the Everyone role, through a global role (every Domain), or through a domain role on that Domain.
This needs no change to the Casbin matcher: `p.sub == "*"` and `g3` already ignore the domain.
It needs a new `DomainResolver` whose domain is the resolved id itself: the existing resolvers look up `model.domain_id` of the object and fall back to `*`, where domain roles never match.
This is an exception to "a role holds only permissions of its own scope" (see Role links): a global role may hold domain actions, meaning "in every Domain".

`GLOBAL__CREATE_DATAPRODUCT` and `GLOBAL__CREATE_EXPLORATION` are migrated into `DOMAIN__CREATE_DATA_PRODUCT` and `DOMAIN__CREATE_EXPLORATION` on the same roles.
Creating an Exploration checks `DOMAIN__CREATE_EXPLORATION` in the same way, so a Domain can allow Explorations without allowing Data Products.
Deleting an Exploration checks `GLOBAL__CREATE_EXPLORATION` today. That is a bug: deletion must check a delete permission, not the create permission. It is fixed before the migration, or Exploration owners lose the right to delete once the global action is gone.

A Domain without role assignments is neither open nor closed: creating there depends only on the global grant.
After the migration every organisation behaves as today, because Everyone still holds the create action.
This default is not least privilege. It is chosen so existing organisations see no change; restricting creation is an explicit admin action.
To manage creation per Domain, an admin removes `DOMAIN__CREATE_DATA_PRODUCT` from Everyone (and from any other global role) and gives each Domain's team the domain Owner role or a custom domain role holding it.
An organisation that restricts per Domain must also keep the global grant restricted. This is a deliberate trade-off for keeping the global model available.

Changing a Data Product's domain moves to its own endpoint. The general update endpoint no longer accepts a domain change, so `domain_id` leaves `DataProductUpdate` (it stays on `DataProductCreate`), with the edit form, SDK and CLI following.
The endpoint requires both `DATA_PRODUCT__UPDATE_PROPERTIES` on the product and `DOMAIN__CREATE_DATA_PRODUCT` on the target domain, as two `Authorization.enforce` dependencies; the second resolves the domain from the request body.
It is the only route that combines two permissions.
Without the target check, a user could create a product in a Domain where they may create and move it into one where they may not. Without the product check, anyone who may create in a Domain could pull any product into it, and role links would give that Domain's role holders access to it.
A move replaces the access inherited from the old Domain with the access inherited from the new one.

Data Products are created only through `POST /data_products` and Explorations only through `POST /explorations`; the CLI and SDK call the same API, and MCP does not create either.
One more route moves products between Domains: `PUT /domains/migrate/{from_id}/{to_id}` moves every Data Product and Exploration of a Domain to another, so a Domain that still has products can be deleted.
It keeps its `GLOBAL__UPDATE_CONFIGURATION` check. Holders of that action can already rename and delete Domains, so moving their products is the same level of trust, and it deliberately overrides per-Domain restrictions.
These four routes are the complete set of entry points to protect.

The create form lists only the Domains where the user may create, through a filter on the domain list endpoint (`GET /domains?action=...`).
Every UI gate that checks the create permission without a domain uses the same filter and shows its create button when the list is not empty: the create form and the Data Products and Output Ports tabs in Product Studio.
The Exploration create flows (the new-exploration form in the cart and the Explorations tab) do the same with `DOMAIN__CREATE_EXPLORATION`.
A check with domain `*` passes only for Everyone and global roles, so without this, users who may create only through a domain role would see no create button.

Existing Data Products, Explorations and their role assignments are untouched. The new check applies to creating and to changing a domain, not to products already in a Domain.

### Role links

A role holds only permissions of its own scope.
Lower-level permissions come only from links between role definitions:

* A domain role can link to one Data Product role. Holding a domain role such as Domain Lead on a Domain implies its linked Data Product role, such as Domain Steward, on every Data Product in that Domain, including ones created later. Explorations keep their user-specific ownership ([ADR-0023](./0023-external-identities-group-based-auth.md)) and do not inherit roles.
* A Data Product role can link to one Output Port role. Holding Domain Steward on a Data Product implies its linked Output Port role, such as Port Steward, on every Output Port of that product.
* Links chain: Domain Lead on a Domain implies Port Steward on every Output Port of every product in that Domain.
* Each role links to at most one role, exactly one level down. Several roles may link to the same role.

For example, an admin defines three roles and links them:

* Domain role "Domain Lead", linked to Data Product role "Domain Steward".
* Data Product role "Domain Steward" (`DATA_PRODUCT__UPDATE_PROPERTIES`), linked to Output Port role "Port Steward".
* Output Port role "Port Steward" (`OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST`).

Alice holds Domain Lead on the Finance Domain. Finance has the Data Products Invoices (Discoverable) and Payroll (Hidden); Invoices has the Output Port "Paid invoices". Marketing has the Data Product Campaigns.

| Alice wants to                                       | Result  | Why                                                                         |
|------------------------------------------------------|---------|-----------------------------------------------------------------------------|
| Edit the description of Invoices                     | Allowed | Domain Lead on Finance implies Domain Steward on Invoices                   |
| See Payroll in the product list                      | Allowed | A linked domain role counts as membership                                   |
| Approve a Data Product's request for "Paid invoices" | Allowed | Domain Steward on Invoices implies Port Steward on its Output Ports         |
| Edit a product created in Finance next week          | Allowed | Links apply to every product in the Domain, including later ones            |
| Edit Campaigns                                       | Denied  | Her role is held on Finance only                                            |
| Add an Owner to Invoices                             | Denied  | Domain Steward holds no user actions, and ownership is never inherited      |

When an admin unlinks Domain Steward from Port Steward, Alice can no longer approve requests on "Paid invoices" and needs no other change. When Invoices moves to Marketing, she can no longer edit Invoices or approve requests on "Paid invoices".

Links belong to the role system, not to a Domain or product: an admin sets them once on the role definitions.
A role that is the target of a link cannot be deleted; the admin removes the link first, so access never disappears without the admin seeing why. Deleting the source role removes its own link. Either way the link rules are cleared in both `g` and `g2`.
Changing a link changes access wherever the upper role is assigned, as fast as any other role change reaches every backend replica. Inherited roles are not stored, so there is nothing to keep in sync beyond the link rules themselves.

`/authz/access`, which the UI uses to show or hide actions, resolves the domain and parent from the resource on the server instead of taking the domain from the client.
Today it uses domain `*` when the client sends none, which almost every UI check does, so inherited access would never show; and a client-supplied domain could claim a role from another Domain.

Access is the union of direct and inherited roles: a user with a direct role on a product, an inherited one, or both, has the matching access; a user with neither has none.
The UI shows an inherited role on the product or Output Port with its source ("Domain Steward, via Domain Lead on Finance"). It cannot be removed there; you remove the domain assignment instead.

Inherited roles count as membership for visibility ([ADR-0022](./0022-data-product-visibility.md)).
Opening a single hidden product goes through Casbin, which links cover.
Lists and search use the SQL visibility filter (`_member` in `database/visibility.py`), which today only reads direct assignments; it is extended with domain assignments of roles that link to a Data Product role, so their holders see the hidden products in their Domain.
A domain role without a link, such as the built-in domain Owner, does not count as membership, so lists and single-product reads always agree.
`_member` is also used by `_consumes`, so a holder of a linked domain role sees the Invite only Output Ports that products in their Domain consume, exactly like a direct Member of those products.
The Member definition and the Invite only rule in `CONTEXT.md` change to "held directly, through a group, or through a linked domain role".

Today a Data Product role can hold Output Port permissions, which the `parent` matcher (`g(r.sub, p.sub, r.parent)`) applies to the product's Output Ports.
Custom roles may do this, and so do the built-in ones: `Role.validate_permissions` adds `HIDDEN__OUTPUT_PORT__READ` to every Data Product role, and the Data Product Owner holds `OUTPUT_PORT__UPDATE_QUERY_STATS`.

* The hidden read actions (`HIDDEN__DATA_PRODUCT__READ`, `HIDDEN__OUTPUT_PORT__READ`) are a second exception to "own scope only". Admins cannot edit them; the system adds them so Members can read their own hidden products and private Output Ports.
* Every other Output Port permission on a Data Product role moves into an Output Port role that the original role links to, so access is the same before and after. The Data Product Owner links to a new built-in Output Port role holding `OUTPUT_PORT__UPDATE_QUERY_STATS`. An Owner role can be the source of a link, only not its target.
* The existing Output Port roles are reviewed as part of this migration, so the roles that result from it form a coherent set rather than one generated role per mixed role.

#### Casbin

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

`CasbinSync` rebuilds every rule type from the database (`replace_all`), so domain assignments, link rules and `g2` membership rules must be built there too, with a `g2` rule type in `core/authz/rules.py`. Otherwise every rebuild removes them.
The rebuild only runs at startup and when seeding, so every write also updates the enforcer itself: creating and deleting domain role assignments, adding and removing link rules in both `g` and `g2`, and the `g2` membership rule in `assign_group_memberships` and `revoke_group_memberships`.

### Ownership

Ownership stays a direct assignment.
A role with the Owner prototype cannot be a link target, at any level.
This follows the current rule that a group cannot own a Data Product, and for the same reason: ownership names the specific users responsible for a product. Inherited through a Domain, it would spread to everyone holding the domain role, and no one would really own the product.
All existing owner rules keep working on direct assignments only: the owners named at creation become direct Owners, a product needs at least one direct Owner, Owners are users, and the owner list drives notifications.
An organisation that wants domain-level control over its products links its domain role to a custom Data Product role, such as "Domain Steward", with the permissions it needs.
A linked role may hold user actions such as `DATA_PRODUCT__CREATE_USER`. Its holders can then add direct Owners, themselves included, to every product in the Domain; an admin who puts user actions on a linked role delegates ownership on purpose.

### Events

Domain role assignments emit `domain_role_assignment.event` on insert, update and delete, mirroring `data_product_role_assignment.event` ([ADR-0015](./0015-enriched-webhook-events.md), [ADR-0020](./0020-registering-events.md)).
Inherited roles emit no per-product events; a consumer derives them from the domain assignment and the role links.
Provisioners that grant platform access from `data_product_role_assignment.event` alone will not see inherited access until they also handle domain assignments and links.
Changing a link emits a new `role.event`, registered as in [ADR-0020](./0020-registering-events.md), since it changes a role definition. No role event exists today.
`domain.event` already fires on Domain insert, update and delete, so Provisioners can already provision domain-level infrastructure.
Provisioning domain roles into platforms (for example syncing them to platform groups) is not part of this decision.

### Confirmation

The decision is implemented in these follow-up stories:

1. Bug: deleting an Exploration checks the create permission instead of a delete permission. Prerequisite for story 3.
2. Domain role assignments: table, API, Casbin `g2` rules built in `CasbinSync` and written on every change, `domain_role_assignment.event`, and `g2` membership rules so group members inherit domain roles.
3. `DOMAIN__CREATE_DATA_PRODUCT` and `DOMAIN__CREATE_EXPLORATION`: migration from the `GLOBAL__*` actions (including `backend/sample_data.sql` and `demo/*/portal_seed.sql`), the `DomainResolver`, and the create checks against the target domain.
4. A separate endpoint to change a Data Product's domain, checked on the product and on the target domain; `domain_id` removed from `DataProductUpdate`, the edit form, SDK and CLI.
5. Role links: model, link rules built in `CasbinSync` and written on every change, `g2` domain matching, `/authz/access` resolving the domain from the resource, the seed files, the SQL visibility filter, no links to Owner roles, no deleting a link target, the new `role.event`, the migration of roles that mix scopes together with a review of the Output Port roles, and the `CONTEXT.md` update for Member and Invite only.
6. Domain roles UI: assignments on the Domain page; on the Roles page a Domain tab with the domain actions, `DOMAIN__CREATE_*` in the Global table instead of the `GLOBAL__CREATE_*` actions, Output Port permissions removed from the Data Product table, and links; inherited roles with their source on products and Output Ports. Needs mockups.
7. Create buttons and forms: Domains filtered by permission, in the Data Product create form, the Product Studio tabs and the Exploration create flows. Needs mockups.
8. Demo: the `demo/basic` Provisioner creates and removes a Postgres schema per Domain from `domain.event`.
9. Docs: domain roles, role links, and the recipe to restrict creation per Domain.

## Pros and Cons of the Options

### Option A1: Reuse the existing domain scope

* **Good, because** Casbin, the role scopes and the domain resolvers already support it; only assignments, API and UI are missing.
* **Good, because** domain roles look and behave like Data Product and Output Port roles, including group assignment and events.
* **Bad, because** group inheritance does not reach `g2` today and needs a model change.

### Option A2: Fixed domain roles

* **Good, because** it is simpler to explain.
* **Bad, because** it is inconsistent with the other scopes, where admins define roles.

### Option A3: Per-domain allow-list

* **Good, because** it is the smallest change that restricts creation per Domain.
* **Bad, because** it is a second authorization mechanism next to RBAC, and it does not make the Domain a unit that grants access to its products.

### Option B1: Domain only

* **Good, because** creation is always managed per Domain.
* **Bad, because** every organisation must assign domain roles before anyone can create a Data Product, which is a breaking change for organisations that do not care.

### Option B2: Global or domain, one action

* **Good, because** organisations choose: nothing changes until an admin removes the global grant.
* **Good, because** it is one action and one check, with no change to the Casbin matcher.
* **Bad, because** an organisation restricting per Domain must remember to remove the action from every global role; a forgotten global grant silently allows creation everywhere.
* **Neutral, because** it bends the "own scope only" rule for global roles.

### Option B3: Open or restricted Domains

* **Good, because** the state of a Domain is visible at a glance.
* **Bad, because** it adds a second switch next to RBAC, and Casbin cannot deny, so "restricted" would still have to be built from grants.

### Option C1: Mixed permissions

* **Good, because** Casbin already supports it, with no new model.
* **Bad, because** the same permission can come from roles at three levels, which makes access hard to audit.
* **Bad, because** a domain role has to repeat Data Product permissions instead of reusing a Data Product role.

### Option C2: Role links

* **Good, because** there is one way to get lower-level permissions, and the UI can always show where an inherited role comes from.
* **Good, because** existing Data Product and Output Port roles are reused as they are.
* **Bad, because** it changes today's behaviour for custom roles that mix scopes and needs a migration.
* **Bad, because** inherited roles are not stored, so the SQL visibility filter has to work them out from domain assignments and links.
* **Neutral, because** one link per role rules out a domain role that implies two Data Product roles; an organisation needing that defines a role combining them.

### Option D1: Owners are direct assignments only

* **Good, because** the owner rules keep working unchanged, and they are computed in several places from the assignment tables.
* **Good, because** a product never loses its last Owner through a domain change.
* **Bad, because** domain stewards do not get owner notifications or appear as owners.
* **Neutral, because** ownership can still be delegated through a Domain by putting user actions on a linked role. Organisations that want this use it as a feature; others leave user actions off linked roles. The Owners added this way are direct assignments, so the owner rules hold, but they stay when the domain assignment is removed.

### Option D2: Inherited Owners always count

* **Good, because** an organisation can manage ownership fully through Domains.
* **Bad, because** every owner rule must include inherited owners, removing a domain assignment can leave products without an owner, and it conflicts with assigning domain roles to groups.

### Option D3: Per-link ownership flag

* **Good, because** each organisation chooses.
* **Bad, because** it has the costs of Option D2 plus a setting that is hard to explain.

### Option D4: The linked role decides

* **Good, because** organisations choose without an extra setting.
* **Bad, because** it has the implementation costs of Option D2 for every link to an Owner role.
