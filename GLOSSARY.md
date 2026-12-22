# Data Product Portal

The portal where teams publish Data Products, expose data through Output Ports, and request access to each other's data.

## Language

### Deployment

**Organisation**:
The company that runs one self-hosted portal deployment and configures its roles, Access Types and Domains.
_Avoid_: tenant, customer

### Domains, products and ports

**Domain**:
A business area that groups Data Products and Explorations. Its namespace never changes, so it can name infrastructure shared by everything in the Domain.

**Data Product**:
A team-owned unit of data work that consumes data through Input Ports and exposes data through Output Ports.

**Output Port**:
A published, consumable dataset owned by one Data Product.
_Avoid_: Dataset

**Input Port**:
A Data Product's approved or pending link to consume another Data Product's Output Port.
_Avoid_: Dataset link

**Technical Asset**:
A physical data resource (a table, an S3 path, a parameter, ...) owned by one Data Product. Output Ports expose Technical Assets.
_Avoid_: Data Output

**Technical Asset Type**:
The installed plugin that defines a Technical Asset's configuration, such as S3 or Glue, identified by its plugin name (e.g. `S3TechnicalAssetConfiguration`).
_Avoid_: plugin type, configuration type

**Environment**:
A stage, such as development or production, that a Data Product's infrastructure can exist in. Each Data Product selects its Environments. Plugins refer to an Environment by its acronym.

**Environment Settings**:
The settings of one Technical Asset that can differ per Environment, declared by its Technical Asset Type with a default per Environment.

**Consuming Data Product**:
A Data Product that has an approved Input Port on a given Output Port.
_Avoid_: Consumer (when the Data Product is meant, not a user)

**About**:
The long-form, rich-text description of a Data Product or Output Port, edited by its owners.

**Announcement**:
A message the producing team posts on an Output Port for the members of its Consuming Data Products and the owners of its consuming Explorations.
_Avoid_: Broadcast, Message

### Visibility and access

**Visibility**:
Whether a Data Product is Discoverable (visible to every authenticated user) or Hidden (visible only to its Members and admins). Fixed at creation.
_Avoid_: Private Data Product, public Data Product

**Member**:
A user with an approved role on a Data Product, held directly or through one of their groups. A pending or denied request does not make someone a Member.
_Avoid_: owner, team member (when meaning any role)

**Admin**:
A user with an active Elevation, who sees and may do everything. The system account holds a permanent Elevation. Groups and machine users are never admin.
_Avoid_: superuser

**Elevation**:
A period during which a user is Admin, from when they elevate until its expiry (at most one hour) or until they revoke it. A permanent Elevation has no expiry and cannot be revoked; only the system account (and, in the demos, John) holds one.

**Eligible**:
A user whose global role, held directly or through a group, carries the permission to become admin. Being Eligible does not make someone Admin; they must elevate.
_Avoid_: can become admin (as a user setting)

**Privileged Role**:
A global role that carries the permission to become admin. Only an Admin may change it, its assignments, or the members of a group that holds it.

**Access Function**:
One of three fixed behaviours that governs an Output Port: Auto-approve, Approval required, or Invite only (hidden and approval required).
_Avoid_: private, public

**Access Type**:
An admin-defined label on an Output Port (e.g. "Need to know") that maps to exactly one Access Function. Many Access Types may map to the same Access Function; only the name differs.
_Avoid_: Classification, sensitivity label

### Provisioning

**Provisioner**:
An external service that reacts to portal events and converges infrastructure towards the state of a Data Product, Exploration or Domain.

**Finalizer**:
A name a Provisioner registers on a Data Product, Exploration or Domain to block its deletion until that Provisioner has cleaned up.

### Governance

**Governance score**:
The share of applicable Checks a Data Product passes in its latest Assessment, shown as a percentage.
_Avoid_: maturity, quality score

**Check**:
A built-in rule the portal evaluates for every Data Product, such as whether it has a description. A Check belongs to one Area and earns a fraction between 0 and 1, or does not apply.

**Area**:
A group of Checks that answers one question about a Data Product, such as Discoverability or Reliability.

**Assessment**:
An immutable, point-in-time result of evaluating all Checks for one Data Product. The portal assesses every Data Product daily.
_Avoid_: evaluation (in the UI), scan

**Assessment revision**:
The version of the Check definitions an Assessment was made with. It changes when Checks are added or their meaning changes, so older Assessments keep their own meaning.

## Relationships

- A **Technical Asset**'s namespace is unique among the **Technical Assets** of the same **Technical Asset Type** in its **Data Product**.
- An **Output Port** has exactly one **Access Type**; its **Access Function** is the Access Type's.
- An **Output Port** of a **Hidden** **Data Product** must have an Access Type mapped to **Invite only**.
- At least one **Access Type** is always mapped to **Invite only**.
- An **Invite only** **Output Port** is seen by admins, **Members** of its owning Data Product, users with an approved role on the Output Port itself, and **Members** of a **Consuming Data Product** that consumes it; nobody else.
- An **Exploration** cannot consume an **Invite only** **Output Port**.
- Consuming an **Invite only** **Output Port** does not make it searchable.
- Anyone who can see an **Output Port** sees which Data Products consume it; a consuming Data Product they cannot see is redacted: its name and namespace are hidden, the requester and reason stay visible.
- A Data Product's **Input Ports** on an **Invite only** **Output Port** are shown only to its **Members** and to those who see that Output Port other than by consuming it.
- Anyone who can see an **Output Port** can read its **Announcements**; only its producing team can post or delete them.
- Anyone who can see a **Data Product** sees its **Governance score**; a **Check** that needs a resource they cannot access is shown as restricted, without its result or details.
- A **Domain** that still has **Data Products** or **Explorations** cannot be deleted.
- A **Domain** with **Finalizers** stays in deleting until every **Provisioner** has removed its own.

## Icons

One icon per concept. The entity icons are the portal's own, drawn on a 24 grid with a 2-unit stroke, exported from `frontend/src/components/icons/`; the rest come from `@ant-design/icons`.

| Concept               | Icon                                                                                                        |
|-----------------------|-------------------------------------------------------------------------------------------------------------|
| Data Product          | `DataProductOutlined`: a ball with a horizontal line below the middle and two short vertical lines above it |
| Output Port           | `OutputPortOutlined`: a quarter-circle slice with an arc around it and an arrow pointing out, top right     |
| Input Port            | `InputPortOutlined`: the Output Port mirrored, the arrow pointing in from the top left                      |
| Domain                | `DomainOutlined`: a rounded square holding three circles, the left one linked to the two on the right       |
| Technical Asset       | `TechnicalAssetOutlined`: a cube; a single Technical Asset shows its platform logo instead                  |
| Exploration           | `ExplorationOutlined`: a trapezoid with a line through it                                                   |
| Consumers             | `InputPortOutlined`                                                                                         |
| Explorer              | `CompassOutlined`                                                                                           |
| About                 | `InfoCircleOutlined`                                                                                        |
| Data Model            | `FileTextOutlined`                                                                                          |
| Metadata              | `FileTextOutlined`                                                                                          |
| Technical information | `ControlOutlined`                                                                                           |
| Roles                 | `IdcardOutlined`                                                                                            |
| Access Mode           | `SafetyCertificateOutlined`                                                                                 |
| Access duration       | `ClockCircleOutlined`                                                                                       |
| Pending access        | `HourglassOutlined`                                                                                         |
| Lifecycle             | `SyncOutlined`                                                                                              |
| My Requests           | `CarryOutOutlined`                                                                                          |
| Pending Requests      | `InboxOutlined`                                                                                             |
| Governance score      | `DashboardOutlined`                                                                                         |
| Discoverability       | `ReadOutlined`                                                                                              |
| Interoperability      | `NodeIndexOutlined`                                                                                         |
| Reliability           | `ExperimentOutlined`                                                                                        |
| Reuse                 | `RetweetOutlined`                                                                                           |
