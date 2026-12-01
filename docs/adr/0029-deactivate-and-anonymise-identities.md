# Deactivating and Anonymising Identities

**Status:** Proposed

## Context and Problem Statement

Portal has three identity types: users, groups and machine users ([ADR-0023](./0023-external-identities-group-based-auth.md)).
Today all three are removed with a hard delete.

For groups and machine users this works. Only role assignments and group memberships point at them, and both are removed with the identity with a database cascade.

For users it does not work the same way.
Users are the only identity that acts in requests and ownership. As a result many tables point at them: who requested or decided a role assignment, an input port request or a Technical Asset link, and who owns an Exploration.
Deleting a user who appears in any of these fails with a database error ([#4985](https://github.com/conveyordata/data-product-portal/issues/4985)).
Events already keep a deleted actor's email in `deleted_actor_identifier` since [#4523](https://github.com/conveyordata/data-product-portal/pull/4523), but the other tables have no such fallback.

A hard delete also does not remove access.
Login creates a user just in time from the OIDC token, matching on `external_id` and then on email.
A deleted user who can still sign in at the identity provider comes back on their next login as a new user with a new id.

Portal needs one way to remove a user that keeps the history readable, actually stops the person from using Portal, and still lets a customer erase a person's data on request.

## Decision Drivers

* Keep the audit trail: who requested, decided and owned what stays readable after a user leaves.
* Keep every foreign key valid without reassigning records.
* A removal done by an admin must hold, even if the identity provider still lets the person sign in.
* Let the client honour GDPR law. Typically records about employees are only stored up to X years.

## Considered Options

* **Option 1: Hard delete with a shared placeholder user** — before deleting a user, reassign every reference to one "Deleted user" row ([#4988](https://github.com/conveyordata/data-product-portal/pull/4988)).
* **Option 2: Hard delete with SET NULL or snapshot columns** — make every user reference nullable and copy the user's email into the record, as events do.
* **Option 3: Deactivate, then anonymise on request** — keep the user row, mark it deactivated and hide it where needed. An admin action blanks the personal data on the row when a person asks to be erased.

## Decision Outcome

**Chosen option:** *Option 3: Deactivate, then anonymise on request*.

Removing a user deactivates them. The row and every reference to it stay, so the history keeps showing who did what.
When a person asks to be erased, an admin anonymises the row. The row then acts as its own placeholder: references stay valid and show an anonymised user.

### Deactivate

* `DELETE /api/v2/users/{id}` and the batch delete deactivate the user. The API has no hard delete for users.
  A hard delete is still possible directly in the database, at the operator's own risk. The foreign keys block it while references exist.
* Role assignments stay. Login is refused, so they no longer give access, and reactivating the user gives back exactly what they had.
* A deactivated user who signs in is refused with a message to contact a Portal admin.
  Because login matches on email as well, this also holds when the person returns with a new identity provider subject.
* Reactivation must be executed by an admin explicitly: an admin action, or SCIM `active=true` once SCIM is in place ([ADR-0023](./0023-external-identities-group-based-auth.md)).
* Pending requests made by the user stay as they are. The approver sees that the requester is deactivated and can still decide.
  An input port request is made for a Data Product, which may still need it, disregarding the requester's status. The request is not automatically cancelled.
* Pending requests waiting on the user as approver also stay pending, even when no active approver is left. An admin, or an owner assigned later, decides them.
* Deactivated users are filtered out only where people are added or chosen, and where Portal sends messages:
  * user pickers, such as adding a role assignment or an owner,
  * notification and email recipients.

The user list shows deactivated users with small status (tag, or just text to be seen in design).
Every other place, such as requests, events and owners, keeps showing them as deactivated.
There is no global query filter: most views need to show deactivated users, and a global filter would hide them from those views without anyone noticing.

### Anonymise

Anonymise is a manual admin action on a deactivated user, for erasure requests. It blanks the first name, last name, email and `external_id` on the user row.
Events only copy a user's email into `deleted_*_identifier` when the user row is deleted ([#4523](https://github.com/conveyordata/data-product-portal/pull/4523)), so the events of a deactivated user hold no email.

The user id stays, so events and records still link to each other without naming anyone.
With the `external_id` and email gone, nothing leads back to the old row. If the person ever returns, they come back as a new user.
Free text the user wrote, such as request justifications, stays. It should not contain personal data.

### Groups and machine users

Groups and machine users keep the hard delete. Nothing in a request, a decision or ownership points at them, so deleting them loses no history beyond what events keep.
If a request, decision or ownership column starts to reference groups or machine users, this decision must be revisited.

### Confirmation

* The users table has a deactivated state, and the user delete endpoints set it instead of deleting the row.
* Login refuses a deactivated user, matched by `external_id` or email.
* Admins can reactivate and anonymise a user.
* User pickers and notification recipients skip deactivated users. The user list shows their status.
* Deleting a user who requested, decided or owns something no longer fails.
* Group and machine user delete endpoints are unchanged.

## Pros and Cons of the Options

### Option 1: Hard delete with a shared placeholder user

* **Good, because** foreign keys stay valid and the API contract does not change.
* **Good, because** no personal data stays on the domain tables.
* **Bad, because** who requested, decided or owned something is lost from every record. Only events still know.
* **Bad, because** it needs a seeded placeholder row that must be hidden from lists, notifications and login.
* **Bad, because** it does not stop access: the person comes back as a new user on their next login.

### Option 2: Hard delete with SET NULL or snapshot columns

* **Good, because** it uses standard database behaviour.
* **Bad, because** every reference becomes nullable, and every view must handle a missing user.
* **Bad, because** snapshot columns spread the user's email over many tables, which makes erasure harder.
* **Bad, because** it does not stop access, as in Option 1.

### Option 3: Deactivate, then anonymise on request

* **Good, because** the full history stays and nothing needs reassigning.
* **Good, because** a refused login makes the removal hold, and reactivation is simple.
* **Good, because** the client can erase a person without breaking any reference.
* **Neutral, because** anonymising is manual. Portal does not anonymise users after a retention period.
* **Bad, because** queries that pick or notify users must skip deactivated users.
* **Bad, because** an email stays taken by its deactivated user until the user is anonymised.
* **Bad, because** free text written by the user is not anonymised automatically.

## Open Questions

* Ownership: a Data Product, Output Port or Exploration whose owners are all deactivated has no active owner. Portal must make clear what is no longer owned, so admins can hand it over, including the pending requests on it that no active approver can decide. How is left to a follow-up.
* Users deleted before this decision: their emails stay in `events.deleted_*_identifier` and no user row is left to anonymise. Clearing them needs its own action or migration.
* Retention: anonymising users automatically some time after deactivation would let the controller set a retention period. It is not part of this decision.
* Data outside the Portal database, such as product analytics and application logs, is not covered. Their retention is set by whoever runs them.
