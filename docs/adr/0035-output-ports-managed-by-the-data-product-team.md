# Output Ports Are Managed by the Data Product Team

**Status:** Proposed

## Context and Problem Statement

An Output Port belongs to exactly one Data Product ([ADR-0001](./0001-datasets-single-parent.md)), yet it has a team of its own.
Creating an Output Port requires at least one owner, its last owner cannot be removed, users can request to join it, and admins define separate Output Port roles.

A Data Product role can also hold Output Port permissions, which apply to every Output Port of the product. The built-in Data Product Owner role holds them by default.
So the same permission can come from two teams, and the two are not treated alike:

* Approval emails and Output Port notifications go to the Output Port team only. A Data Product Owner who may approve a request gets no email about it.
* "Assigned to me" in Product Studio lists only the Output Ports where the user has an Output Port role.
* Output Port roles can be given to users only, while Data Product roles can also be given to groups and machine users ([ADR-0023](./0023-external-identities-group-based-auth.md)).

Who is responsible for an Output Port, and where do the permissions to manage it come from?

## Decision Drivers

* One answer to "who is responsible for this Output Port?" and to "why do I have this access?".
* Strong product boundaries: a Data Product is the unit of ownership.
* An upgrade gives nobody access that no one chose to give.
* Less to maintain: one team, one set of assignments and one set of role definitions for a product and its Output Ports.

## Considered Options

* **Option 1: Keep the Output Port team**: Output Ports keep their own roles, assignments and owners, and a Data Product role can link to an Output Port role.
* **Option 2: Remove only the Output Port Owner**: the Data Product's Owners own its Output Ports; custom Output Port roles can still be assigned per Output Port.
* **Option 3: No assignments, but separate Output Port roles**: Output Port roles stay as definitions, and a Data Product role gets Output Port permissions only by linking to one.
* **Option 4: Data Product roles cover the Output Ports**: Output Port permissions sit directly on Data Product roles; Output Port roles and assignments disappear.

## Decision Outcome

**Chosen option:** *Option 4: Data Product roles cover the Output Ports*, because it leaves one team and one role to look at, and the authorization model already supports it.

A role on a Data Product applies to all its Output Ports, including ones added later. Whoever may approve access requests on one Output Port of a product may approve them on all of them.
Which actions someone may do still depends on their role: an Owner can approve requests while a Member cannot.
Output Ports that need different approvers belong in separate Data Products.

### Roles and permissions

* `Scope.DATASET` roles and the Output Port role assignments are removed.
* Data Product roles hold `DATA_PRODUCT__*` and `OUTPUT_PORT__*` permissions. Admins set both on the Data Product role on the Roles page.
* The actions for joining and managing the Output Port team are removed: `GLOBAL__REQUEST_OUTPUT_PORT_ACCESS`, `OUTPUT_PORT__CREATE_USER`, `OUTPUT_PORT__UPDATE_USER`, `OUTPUT_PORT__DELETE_USER` and `OUTPUT_PORT__APPROVE_USER_REQUEST`.
* Creating an Output Port gives its creator no extra permissions. A role that holds `DATA_PRODUCT__CREATE_OUTPUT_PORT` without `OUTPUT_PORT__*` permissions can create an Output Port but not edit it afterwards.
* Where an earlier ADR gives something to "the Output Port owner", it now goes to whoever holds the matching permission through a Data Product role.
* A domain role reaches Output Ports through the Data Product role it links to ([ADR-0031](./0031-domain-roles.md)).

### What users see

* The Output Port page has no Team tab. It shows the Owners of the Data Product, with a link to the product's team.
* Creating an Output Port asks for no owners.
* "Assigned to me" and the role filter for Output Ports in Product Studio use the user's role on the Data Product.
* Approval emails go to everyone on the Data Product team who may approve, including through a group. Output Port notifications go to the Data Product team.
* An Invite only Output Port is seen by admins, Members of its Data Product and those who consume it.
* History entries about former Output Port roles stay readable.

### Upgrade

The migration deletes all Output Port roles and their assignments. It promotes nobody.
The built-in Data Product Owner role gets the `OUTPUT_PORT__*` permissions it lacks, so every product has a role that can manage its Output Ports, also where an admin had taken them off. No other role gains permissions, and the removed actions are taken off every role.

* Someone with a role on an Output Port but not on its Data Product loses it. The Data Product still has an Owner, but that can be a deactivated user ([ADR-0029](./0029-deactivate-and-anonymise-identities.md)); an admin then adds an active one.
* Someone with a stronger role on an Output Port than on its Data Product keeps only the Data Product role.
* Data Product roles other than Owner keep the Output Port permissions they have, which may be none. An admin adds the ones that are missing.

The migration reports the assignments and the roles it deletes, with their permissions. The release notes contain queries to run before the upgrade, so Data Product Owners and admins can prepare. They list these assignments and roles, the Data Products without an active Owner, and the roles that can create an Output Port but not edit it.

The migration sends no webhook events for the assignments it deletes. Where a Provisioner granted platform access from Output Port roles, that access stays until the operator removes it with the report; the release notes say so.

A downgrade recreates the tables and the built-in Output Port Owner role, so creating an Output Port works again. It does not restore custom Output Port roles or assignments, so existing Output Ports then have no owner of their own.

### API and events

This is a breaking change, made in one release without a deprecation period. The behaviour behind the old API is gone, and an endpoint that returned an empty list would suggest that nobody has access.

* The `/v2/authz/role_assignments/output_port` endpoints are removed, with their SDK and CLI code.
* `owners` is removed from the request that creates an Output Port. A request that still sends it is accepted and the field is ignored.
* `output_port_role_assignment.event` is no longer sent. A Provisioner that grants platform access from it uses `data_product_role_assignment.event` instead.

### Confirmation

* Tests show that a Data Product role gives its permissions on every Output Port of the product and on none of another product, for users and for groups.
* Tests cover the recipients of approval emails and notifications, and the "assigned to me" list.
* A migration test shows that only the Data Product Owner role gains permissions, that the report lists every deleted assignment and role, and that an Output Port can be created after a downgrade.
* The Output Port role scope, tables, endpoints and event no longer exist in the backend, frontend, SDK, CLI and seed files.
* `GLOSSARY.md`, the RBAC documentation and the release notes describe the new model.

## Pros and Cons of the Options

### Option 1: Keep the Output Port team

* **Good, because** nothing breaks and nobody loses access.
* **Good, because** a product can have different approvers per Output Port.
* **Bad, because** there are two teams to keep up to date, and two places to look for who is responsible.
* **Bad, because** every feature that depends on a role, such as emails, visibility and groups, has to handle both teams.

### Option 2: Remove only the Output Port Owner

* **Good, because** ownership is clear, and different approvers per Output Port stay possible.
* **Bad, because** both teams, both role scopes and the code for them remain.

### Option 3: No assignments, but separate Output Port roles

* **Good, because** every role holds permissions of one scope only.
* **Good, because** several Data Product roles can share one Output Port role.
* **Bad, because** the link is the only way to use an Output Port role, so it is an extra step for admins without giving them more control.
* **Bad, because** Data Product roles that hold Output Port permissions today need a migration to generated roles.

### Option 4: Data Product roles cover the Output Ports

* **Good, because** there is one team, and one role that shows what someone may do on a product and its Output Ports.
* **Good, because** groups and domain roles reach Output Ports without extra work.
* **Good, because** a table, a role scope, a set of endpoints and an event disappear.
* **Bad, because** permissions cannot differ between Output Ports of the same product.
* **Bad, because** some people lose access in the upgrade until a Data Product Owner adds them or an admin extends their role.
* **Bad, because** it breaks API clients and Provisioners that use Output Port roles, and platform access granted from those roles has to be cleaned up by hand.
* **Neutral, because** Data Product Owners get more emails; they can share the work by giving another Data Product role the permission to approve.
