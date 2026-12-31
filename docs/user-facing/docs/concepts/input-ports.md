---
id: input-ports
title: Input Ports
sidebar_position: 5
---

# Input Ports

**Input Ports** are logical counterparts of **[Output Ports](./output-ports)**.
Their function is to record and facilitate access to the data of other products.
Both **[Data Products](./data-products)** and **[Explorations](./explorations)** can have Input Ports, and so can a user or group that an Output Port owner grants access directly.
See [Choosing How to Consume](./choosing-how-to-consume) for when to use which.

## What’s in an Input Port?

An Input Port is a relatively lightweight concept.
It mainly exists to establish a link between a consumer, a **[Data Product](./data-products)**, **[Exploration](./explorations)**, user or group, and the **[Output Port](./output-ports)** of the producing **[Data Product](./data-products)**.
As such, the Input Port contains the "data agreement" for this link:
what is the justification for accessing this data, for what period of time, who were the requesting and approving parties, ...

## Access Management

Input Ports allow tracking the consumers of a certain **[Output Port](./output-ports)**.
By listing all the consuming Input Ports, an Output Port owner can easily track the usage of their assets.
Users who can approve access requests can also grant access directly from the Output Port's **Consumers** tab by selecting a Data Product or Exploration, providing a business justification, and choosing an access mode when the Output Port has access modes configured.
This is the only way to add consumers to an Invite only Output Port; Explorations can't consume Invite only Output Ports.
A direct grant also restores access for consumers whose earlier access was denied, revoked, expired or cancelled.
The consumer's team and the other Output Port owners are notified when access is granted.
The owner of the data always stays in control, and can **revoke** a consumer's access at any time.

An Output Port owner can also grant a user or group access, when every Technical Asset of the Output Port allows Users and groups. An admin sets this per Technical Asset type under **Settings → Access Policy → Consumer Access**. Such a grant is permanent, and the Output Port's team is notified. Machine users can't be granted access this way; they consume through a Data Product. Deleting a group removes its access.

Access can be granted **permanently** or **time-bound** (valid for a limited number of days), depending on the portal's [Access Duration Policy](./output-ports#access-duration-policy) for the consuming type and what the requester asked for.
A time-bound grant goes through a lifecycle: requested, then approved or denied, and — once approved — either renewed before it lapses, revoked, or left to expire.
As long as a request is pending, you can cancel it under **Product Studio → My Requests**. For a Data Product that takes a role that may revoke Output Port access, and for an Exploration you have to be its owner; both can also be cancelled on the **Input Ports** tab. A request for a user or group can only be cancelled by the person who made it. Cancelling a pending renewal keeps the current access.
Every request, renewal, approval, denial, cancellation and revocation is kept as history on the Input Port, so nothing is silently overwritten.

---
