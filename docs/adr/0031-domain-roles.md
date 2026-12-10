# Domain Roles and Role Links

**Status:** Proposed

## Context and Problem Statement

A Domain groups Data Products and Explorations, but in Portal it is little more than a name and an attribute on a Data Product.
Who may create a Data Product is a global decision: `POST /data_products` checks `GLOBAL__CREATE_DATAPRODUCT` with no domain, and the Everyone role holds that permission by default.
Explorations work the same way with `GLOBAL__CREATE_EXPLORATION`.
There is no way to control who can create Data Products in a Domain. That permission belongs at domain level: a Domain owns a set of Data Products and needs working RBAC.

The authorization model already has an unused domain level.
The Casbin model defines `g2 = user, role, domain` and checks `g2(r.sub, p.sub, r.dom)`, roles have `Scope.DOMAIN`, and every Data Product and Output Port check already resolves the domain from `data_product.domain_id`.
What is missing is everything around it: there is no domain role assignment table, API or UI, no `g2` rules are built, and no permission is scoped to a domain.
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

How this maps onto the current code (Casbin rules, resolvers, the visibility filter, UI gates) and the follow-up stories are in [the implementation reference](./reference/0031-domain-roles-implementation.md).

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
Like the other Owner roles it can only be given to users, and it links to no Data Product role.
Its holders can still assign any domain role on their Domain, themselves included, so a domain Owner can give themselves a linked role and with it access to every product in the Domain, Hidden ones too. This is accepted, like delegated ownership (see Ownership): an admin who gives out user actions on a Domain trusts the holder with the Domain's products.
Nobody receives it automatically when a Domain is created, because Domains are created by holders of `GLOBAL__UPDATE_CONFIGURATION`, not by the team that will use them.
Editing and deleting the Domain itself stays behind `GLOBAL__UPDATE_CONFIGURATION`, as today.
Deleting a Domain removes its role assignments and emits a delete event for each.

### Who can create a Data Product in a Domain

Creating a Data Product checks `DOMAIN__CREATE_DATA_PRODUCT` against the domain in the request body.
The check passes when the user holds the action through the Everyone role, through a global role (every Domain), or through a domain role on that Domain.
This needs no change to the Casbin matcher, only a resolver that takes the domain from the request.
This is an exception to "a role holds only permissions of its own scope" (see Role links): a global role may hold domain actions, meaning "in every Domain".

`GLOBAL__CREATE_DATAPRODUCT` and `GLOBAL__CREATE_EXPLORATION` are renamed to `DOMAIN__CREATE_DATA_PRODUCT` and `DOMAIN__CREATE_EXPLORATION`. They keep their stored values, 102 and 108, so every role that held them holds the domain action without a migration, and its meaning for those roles does not change.
Creating an Exploration checks `DOMAIN__CREATE_EXPLORATION` in the same way, so a Domain can allow Explorations without allowing Data Products.

A Domain without role assignments is neither open nor closed: creating there depends only on the global grant.
After the rename every organisation behaves as today, because Everyone still holds the create action.
This default is not least privilege. It is chosen so existing organisations see no change; restricting creation is an explicit admin action.
To manage creation per Domain, an admin removes `DOMAIN__CREATE_DATA_PRODUCT` from Everyone (and from any other global role) and gives each Domain's team the domain Owner role or a custom domain role holding it.
An organisation that restricts per Domain must also keep the global grant restricted. This is a deliberate trade-off for keeping the global model available.

Changing a Data Product's domain moves to its own endpoint. The general update endpoint no longer accepts a domain change, so `domain_id` leaves `DataProductUpdate` (it stays on `DataProductCreate`), with the edit form, SDK and CLI following.
The endpoint requires both `DATA_PRODUCT__UPDATE_PROPERTIES` on the product and `DOMAIN__CREATE_DATA_PRODUCT` on the target domain.
It is the only route that combines two permissions.
Without the target check, a user could create a product in a Domain where they may create and move it into one where they may not. Without the product check, anyone who may create in a Domain could pull any product into it, and role links would give that Domain's role holders access to it.
A move replaces the access inherited from the old Domain with the access inherited from the new one.

Data Products are created only through `POST /data_products` and Explorations only through `POST /explorations`; the CLI and SDK call the same API, and MCP does not create either.
One more route moves products between Domains: `PUT /domains/migrate/{from_id}/{to_id}` moves every Data Product and Exploration of a Domain to another, so a Domain that still has products can be deleted.
It keeps its `GLOBAL__UPDATE_CONFIGURATION` check. Holders of that action can already rename and delete Domains, so moving their products is the same level of trust, and it deliberately overrides per-Domain restrictions.
These four routes are the complete set of entry points to protect.

The UI offers only the Domains where the user may create, and shows a create button when there is at least one.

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
A role that is the target of a link cannot be deleted; the admin removes the link first, so access never disappears without the admin seeing why. Deleting the source role removes its own link.
Changing a link changes access wherever the upper role is assigned, as fast as any other role change reaches every backend replica. Inherited roles are not stored, so there is nothing to keep in sync beyond the link rules themselves.

The access checks the UI uses to show or hide actions resolve the Domain from the resource on the server, so inherited access shows and a client cannot claim a role from another Domain.

Access is the union of direct and inherited roles: a user with a direct role on a product, an inherited one, or both, has the matching access; a user with neither has none.
The UI shows an inherited role on the product or Output Port with its source ("Domain Steward, via Domain Lead on Finance"). It cannot be removed there; you remove the domain assignment instead.

Inherited roles count as membership for visibility ([ADR-0022](./0022-data-product-visibility.md)), in lists and search as well as when opening a single product, so holders of a linked domain role see the hidden products in their Domain.
A domain role without a link, such as the built-in domain Owner, does not count as membership, so lists and single-product reads always agree.
A holder of a linked domain role also sees the Invite only Output Ports that products in their Domain consume, exactly like a direct Member of those products.
Inherited roles also count for notifications: a holder of a linked domain role receives the approval requests and Announcements that a direct holder of the inherited role receives.
The Member definition and the Invite only rule in `CONTEXT.md` change to "held directly, through a group, or through a linked domain role".

Today a Data Product role can hold Output Port permissions, which apply to the product's Output Ports.
Custom roles may do this, and so do the built-in ones: every Data Product role gets `HIDDEN__OUTPUT_PORT__READ`, and the Data Product Owner holds `OUTPUT_PORT__UPDATE_QUERY_STATS`.

* The hidden read actions (`HIDDEN__DATA_PRODUCT__READ`, `HIDDEN__OUTPUT_PORT__READ`) are a second exception to "own scope only". Admins cannot edit them; the system adds them so Members can read their own hidden products and private Output Ports.
* Every other Output Port permission on a Data Product role moves into an Output Port role that the original role links to, so access is the same before and after. The Data Product Owner links to a new built-in Output Port role holding `OUTPUT_PORT__UPDATE_QUERY_STATS`. An Owner role can be the source of a link, only not its target.
* The existing Output Port roles are reviewed as part of this migration, so the roles that result from it form a coherent set rather than one generated role per mixed role.

Links are role-to-role grouping rules in Casbin, so the matcher in `rbac_model.conf` stays unchanged.
Because a role holds only permissions of its own scope, a link grants nothing outside the resources the upper role is assigned to.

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

The decision is implemented in eight follow-up stories, listed in [the implementation reference](./reference/0031-domain-roles-implementation.md#stories): domain role assignments, the endpoint to change a product's Domain, the domain create actions, role links with the migration of roles that mix scopes, the domain roles UI, the create flows, the demo Provisioner and the docs.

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
* **Neutral, because** whoever may assign domain roles on a Domain can give themselves a linked role and reach every product in it. Organisations that trust their domain Owners with the Domain's products use it as a feature; others give the domain Owner role and other roles with domain user actions to no one, and leave assigning to admins.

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
