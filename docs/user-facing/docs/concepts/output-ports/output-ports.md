---
id: output-ports
title: Output Ports
sidebar_position: 4
---

# Output Ports

**Output Ports** are the abstraction used by Data Products to share technical assets with the outside world in a structured way.
They can be thought of as a logical grouping of **[Technical Assets](../technical-assets.md)** that serve as the primary unit of data access and sharing in the portal.

They allow **data consumers** (other Data Products) to request and consume governed collections of data.

## What is in an Output Port?

An Output Port might contain:
- An S3 export
- A collection of SQL tables
- One or more API endpoints
- Metadata, descriptions, schema information

## Access Management

- Access to Output Ports must be **requested and approved**.
- Approvals go through the owner of the Output Port.
- Once access is granted, the Output Port gets registered as an Input Port of the consuming Data Product.
- Access can be **permanent** or **time-bound**; a time-bound grant expires automatically after a set number of days unless the consumer renews it.
- The Output Port owner can **revoke** a consumer's access at any time, even before it expires.

### Access Duration Policy

Portal admins configure the default access duration per consumer type (Data Products, Explorations, and Users and groups) under **Settings → Access Policy → Access Durations**: whether access defaults to permanent or time-bound, the default number of days, and whether requesters are allowed to ask for the alternative duration type instead.

Access for users and groups starts as permanent. Changing its duration applies to new requests, grants and renewals; existing access keeps its end date. When access of a user or group expires soon, the user or the group's members and the person who requested it are notified, and the Output Port owner can renew it on the **Consumers** tab.

The "expiring soon" warning shown to consumers before a time-bound grant lapses defaults to 14 days out, and can be changed via the `EXPIRING_SOON_THRESHOLD_DAYS` environment variable.

## Quality Control

Data Contracts can be put in place on an Output Port.
This offers an additional way for data owners to communicate expectations to their consumers.

The possibility exists for a Data Product to offer Output Ports that expose similar data, but with different quality guarantees.
One could for instance expose an Output Port that exposes data for reading as soon as it is available, but with little to no guarantees about the quality.
A second Output Port, with a different contract, can be offered that only exposes the data after the data quality checks have completed.
This offers a higher quality guarantee, at the expense of speed.

## Reusability

Output Ports enable **composability**: the output of one Data Product becomes the input to another.

## Representation

Within the Data Product Portal UI **Output Ports** are always represented as **Diamonds**

![Output Port Example](../img/output-port.png)

---
