# Consumption of Data by Dashboards, Applications and End Users

**Status:** Accepted.

## Context and Problem Statement

Portal models two things that hold an Input Port on an Output Port: a Data Product and an Exploration ([ADR-0016](./0016-light-weight-data-products.md)).
A person never holds an Input Port; a person requests one on behalf of a Data Product or an Exploration.

Many consumers produce nothing: a Power BI dashboard for a team, an organisation-wide report, an application or an AI agent, an integration that moves data to another system.
The people who read a dashboard (end users) have no place in Portal.
They cannot discover a dashboard, ask to see it, or be granted the data it shows.

An Exploration does not fill that gap.
Its Input Port carries one business justification, and the people added to the Exploration read under it without a justification of their own.

How a dashboard reads its data decides who needs access:

|                           | Technical identity                            | Viewer identity                                                                       |
|---------------------------|-----------------------------------------------|---------------------------------------------------------------------------------------|
| The dashboard reads with  | Its own identity, such as a service principal | The identity of each person viewing it, such as Power BI single sign-on to Databricks |
| Needs a grant on the data | Only the dashboard's identity                 | Every reader                                                                          |
| What a reader sees        | What the dashboard shows                      | What their own grants allow, with the data platform's row filters and column masks    |

The question is where a dashboard or application lives in Portal, and how its readers get access.

## Decision Drivers

1. Both technical identity and viewer identity work.
2. Every reader has a stated purpose and someone who answers for the access.
3. End users discover a dashboard in Portal and request access to it.
4. The Output Port owner sees who reads their data and can revoke the access.
5. It scales to large Groups of readers that change often.
6. It adds as few concepts as possible.

## Scenarios

| Scenario                          | Description                                                                                                      |
|-----------------------------------|------------------------------------------------------------------------------------------------------------------|
| Team dashboard on own data        | The team that owns a Data Product builds a dashboard on its own data.                                            |
| Organisation-wide dashboard       | About 500 readers who don't know each other and come and go.                                                     |
| Dashboard by another team         | A team builds a dashboard on data owned by other teams.                                                          |
| Combining Data Products           | A dashboard that reads Output Ports of several Data Products.                                                    |
| Different views                   | One dashboard where some readers see personal data or only their own region.                                     |
| Application, agent or integration | An app or agent used by end users, or an integration that moves data to another system with a service principal. |

## Considered Options

### Option 1: Output Ports open to identities

An Output Port can be consumed by Data Products, by identities, or by both, depending on the Technical Assets it holds.
Identities are users and Groups.
A dashboard or app is an Output Port of the Data Product that builds it, opened to identities.

* Each identity requests the Output Port itself, with its own business justification, the way a Data Product requests one today.
* The Output Port's Access Type decides the approval, so an Output Port that needs approval or is Invite only works for identities as it does for Data Products ([ADR-0025](./0025-output-port-access-types.md)).
* Access modes give one Output Port different views, mapped to the tool's audiences and row-level security.
* The owner of the readers is the owner of the Data Product.
* With viewer identity the identity holds the grant on the Output Port; with technical identity it gets the reader role on the dashboard.

A stricter variant splits the two kinds of consumer: Data Products only consume Output Ports, and identities only consume a new concept next to them, an audience.
Everything else stays the same.
The split makes every concept explicit, at the cost of a new concept and of publishing twice when Data Products and people need the same data.

### Option 2: Consumption as a separate concept

A Consumption sits next to Data Product and Exploration.
It holds Input Ports on Output Ports of any Data Products, and its Technical Assets are the dashboards and apps.

* Audiences decide who opens which Technical Asset.
* Every new reader who joins an audience gives a business justification, and the Consumption owner approves.
* The Consumption's owner may differ from the owners of the data.
* With viewer identity the readers of a Technical Asset get the grants of the Input Ports it reads.

### Option 3: Dashboard as an Output Port, readers through Explorations

A dashboard or app is an Output Port of the Data Product that builds it.
A reader, or a Group, requests it through an Exploration.

* The business justification is given once, for the Exploration's Input Port; members of the Exploration read under it.
* Access modes map to the tool's audiences and row-level security.
* With viewer identity the Provisioner grants the Exploration's members the data the dashboard reads.

### How the options differ

* **Who requests access.** In Option 1 the identity itself. In Option 2 the reader joins an audience that the Consumption owner manages. In Option 3 the owner of the Exploration, for its members.
* **Who justifies access.** In Options 1 and 2 every reader, or every Group, gives its own justification. In Option 3 only the Exploration does, and its members have none.
* **Different owners without a Data Product.** Only Option 2 lets a team own a dashboard on other teams' data without creating a Data Product for it.

## Comparison per scenario

| Scenario                          | Option 1: Output Ports open to identities                                       | Option 2: Consumption                                                              | Option 3: Readers through Explorations                                                    |
|-----------------------------------|---------------------------------------------------------------------------------|------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------|
| Team dashboard on own data        | An Output Port on the own Data Product, open to identities                      | A Consumption next to the Data Product; its Input Ports are approved automatically | An Output Port on the own Data Product                                                    |
| Organisation-wide dashboard       | Readers or Groups request the Output Port; its Access Type decides the approval | Readers join an audience; the Consumption owner approves                           | One Exploration per reader or Group; the Output Port owner approves                       |
| Dashboard by another team         | That team creates a Data Product for the dashboard                              | A Consumption owned by that team                                                   | Same as Option 1                                                                          |
| Combining Data Products           | Through the dashboard's own Data Product                                        | Input Ports on several Output Ports                                                | Same as Option 1                                                                          |
| Different views                   | One access mode per view, mapped to the tool's audiences and row-level security | One Technical Asset per view, or viewer identity                                   | Same as Option 1                                                                          |
| Viewer identity                   | Readers hold the grant on the Output Port themselves                            | Readers get the grants of the Input Ports their Technical Asset reads              | The Provisioner grants members the data the dashboard reads                               |
| Application, agent or integration | An app or API is an Output Port; an integration consumes through a Data Product | A Consumption whose Technical Asset reads with a machine user                      | An app or API is an Output Port; an integration is an Exploration owned by a machine user |
| Business justification            | Per request, by a reader or a Group                                             | Per reader who joins an audience                                                   | Once per Exploration                                                                      |
| New concepts                      | None; an audience in the split variant                                          | Consumption and audience                                                           | None                                                                                      |

## Decision Outcome

**Chosen option:** *Option 1: Output Ports open to identities*, with one Output Port serving both Data Products and identities.
Datasets, dashboards and APIs stay one concept, every reader justifies their own access, and Access Types and access modes work the same for every requester.

* **Each organisation decides whether identities consume at all.** Direct consumption by identities is a deployment setting, off by default. When it is off, Portal behaves as before: only Data Products and Explorations consume, and no identity options appear.
* **Identities are users and Groups.** A machine user automates work and consumes through a Data Product, which has an owner and a purpose.
* **The admin decides per Technical Asset type who may consume it**, in Portal's sharing settings: none, only Data Products and Explorations, only identities, or all. Plugins don't set it, because one organisation shares a type with identities and another doesn't. A newly installed type starts as only Data Products and Explorations, and a type set to none cannot be linked to an Output Port. While identity consumption is off, the identity options are not offered. A dashboard type is typically for identities only, a table type for Data Products and Explorations only.
* **The Technical Assets decide who may consume an Output Port.** An Output Port is open to the consumers that all its Technical Assets allow; the owner does not choose. An Output Port without Technical Assets is open to everyone. Identities never receive part of an Output Port.
* **Explorations follow Data Products.** Wherever Data Products may consume, Explorations may too, and Explorations stay as they are.
* **No change cuts out an existing consumer.** Linking a Technical Asset that would narrow an Output Port is refused while a consumer of the excluded kind holds access or has a pending request. The same holds when an admin changes who may consume a type while Output Ports with that type have consumers of the kind it excludes. The refusal names the consumers in the way.
* **Every identity justifies its own access.** Anyone may request for themselves, for other users and for Groups; Portal records one request per identity, with the requester. The Output Port's Access Type decides the approval as for Data Products. An Invite only Output Port is granted to identities by its owner only.
* **A Group is granted as a Group.** Membership is managed by the identity provider; the Provisioner grants the Group on the platform or tool.
* **Identities have their own access duration**, set by the admin next to those of Data Products and Explorations.
* **Identities receive Announcements** of the Output Ports they consume: users directly, Groups through the members Portal knows.
* **Access modes give one Output Port different views for identities too.** A reader requests the mode they need, for example with or without personal data, and justifies it. The Provisioner maps each mode to the platform's row filters and column masks.
* **A restriction is shown where it applies.** An Output Port, and a Technical Asset in the list to link, is labelled only when it is limited to identities, or to Data Products and Explorations.

### Consequences

* A person can hold an Input Port: an Input Port is held by a Data Product or an identity, which changes the data model and the rules that build on it.
* Provisioners learn about grants to identities through their own event, so a Provisioner that does not handle identities keeps working.
* The plugin flag that says whether a type can be linked to an Output Port moves out of the plugin into a Portal setting per type. This is a breaking change for plugin authors. Every type starts on all, also types from plugins added later, except Parameter Store, which starts on none. A custom plugin that was not shareable starts on all too, so its admins set it after upgrading.
* Who may consume an Output Port can change when its Technical Assets change, so the owner sees the restriction on the Output Port and on each Technical Asset before linking it.
* A team that only builds a dashboard on other teams' data creates a Data Product for it.
* A large audience means many requests, unless Groups request or the Access Type approves automatically.
* Users pick between three kinds of consumer; [Choosing How to Consume](../user-facing/docs/concepts/choosing-how-to-consume.md) explains when to use a Data Product, an Exploration or an identity.

## Pros and Cons of the Options

### Option 1: Output Ports open to identities

* **Good, because** it adds no concept: datasets, dashboards and APIs are all Output Ports, found and requested in the marketplace.
* **Good, because** every reader justifies their own access, and the Output Port owner sees each reader and why.
* **Good, because** Access Types and access modes work the same for Data Products and identities.
* **Good, because** with viewer identity the reader holds the grant directly, with no grants passed on through another concept.
* **Bad, because** a person now holds an Input Port: an Input Port is held by a Data Product or an identity, which changes the data model and the rules that build on it.
* **Bad, because** an Output Port is no longer only data that others build on, and who may consume it depends on the Technical Assets it holds.
* **Bad, because** a team that only builds a dashboard on other teams' data needs a Data Product.
* **Bad, because** a large audience means many requests, unless Groups request or the Access Type approves automatically.

### Option 2: Consumption as a separate concept

* **Good, because** a team can own a dashboard or app on other teams' data, from several Data Products, without a Data Product of its own.
* **Good, because** the Output Port keeps meaning data that others build on.
* **Bad, because** it is a new concept in the domain, the UI, authorization and the provisioning events.
* **Bad, because** a producer that builds a dashboard on its own data manages a Data Product and a Consumption.
* **Bad, because** it sits close to the Exploration and makes the difference between the two harder to explain.

### Option 3: Dashboard as an Output Port, readers through Explorations

* **Good, because** it adds no concept and uses the request flow that exists.
* **Bad, because** members of an Exploration read without a justification of their own.
* **Bad, because** the name "Exploration" reads as a step towards a Data Product rather than a request for access with a reason, so the concept has to be renamed in the code, the UI, the API and the docs.
* **Bad, because** an Exploration cannot consume an Invite only Output Port, so sensitive dashboards need that rule revisited.
* **Bad, because** with viewer identity the Provisioner grants members the data behind the dashboard, which is not the Output Port they requested.
