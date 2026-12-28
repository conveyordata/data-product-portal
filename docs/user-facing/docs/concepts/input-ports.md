---
id: input-ports
title: Input Ports
sidebar_position: 5
---

# Input Ports

**Input Ports** are logical counterparts of **[Output Ports](./output-ports)**.
Their function is to record and facilitate access to the data of other products.
Both **[Data Products](./data-products)** and **[Explorations](./explorations)** can have Input Ports.
See [Choosing How to Consume](./choosing-how-to-consume) for when to use which.

## What’s in an Input Port?

An Input Port is a relatively lightweight concept.
It mainly exists to establish a link between a consuming **[Data Product](./data-products)** or **[Exploration](./explorations)**, and the **[Output Port](./output-ports)** of the producing **[Data Product](./data-products)**.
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

Access can be granted **permanently** or **time-bound** (valid for a limited number of days), depending on the portal's [Access Duration Policy](./output-ports#access-duration-policy) for the consuming type and what the requester asked for.
A time-bound grant goes through a lifecycle: requested, then approved or denied, and — once approved — either renewed before it lapses, revoked, or left to expire.
Every request, renewal, approval, denial and revocation is kept as history on the Input Port, so nothing is silently overwritten.

---
