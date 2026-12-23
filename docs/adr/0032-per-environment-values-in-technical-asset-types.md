# Technical Asset Types keep their per-environment values in tables they declare

## Context and Problem Statement

A Technical Asset Type is an installed plugin (ADR-0024). Some of what it needs differs per Environment but is the same for all its Technical Assets. The S3 Technical Asset Type, for example, needs to know which buckets exist in development and in production, and the ARN and KMS key of each.

The portal keeps these values in five tables that predate the plugin system:

```mermaid
erDiagram
    platforms ||--o{ platform_services : groups
    platform_services ||--|| platform_service_configs : "options list"
    platforms ||--o{ env_platform_configs : "per Environment"
    platform_services ||--o{ env_platform_service_configs : "per Environment"
    environments ||--o{ env_platform_configs : ""
    environments ||--o{ env_platform_service_configs : ""
    platforms ||--o{ data_outputs : platform_id
    platform_services ||--o{ data_outputs : service_id
```

* `platforms` is a group label (AWS, Databricks, Snowflake) and `platform_services` a copy of each Technical Asset Type. The portal creates both from plugin metadata at startup.
* `platform_service_configs` holds the list of identifiers a Technical Asset Type offers in its form, such as `datalake`, `ingress` and `egress` for S3.
* `env_platform_service_configs` holds, per Environment and Technical Asset Type, a JSON list with the values behind each of those identifiers, such as a bucket's ARN and KMS key.
* `env_platform_configs` holds, per Environment and group, a JSON document such as an AWS account or a Databricks workspace URL. Only the Databricks and Snowflake console links read it, and each of those groups has one Technical Asset Type.
* Technical Assets (`data_outputs`) point to a group and a Technical Asset Type with `platform_id` and `service_id`, although their configuration already stores the Technical Asset Type.

On top of that, `environments.context` holds the AWS role ARN template for the AWS console sign-in.

So one S3 bucket is described in two portal tables and the plugin that uses them, as untyped JSON. The tables have no admin screen and no write endpoint; seed SQL fills them. Installations run the bundled plugins unchanged and only fill these tables, so whatever replaces them must let an installation enter its own infrastructure without writing a plugin.

This decision is a first step towards the plugin vision, in which plugins support a customer through three phases: registering the infrastructure they already have, automating access, and moving to a standard platform. Registering existing buckets and databases is exactly what these values do.

Which information belongs in plugin code, which in tables the portal team maintains, and which in tables a plugin declares?

## Scope

In scope:

* The rule that decides where information lives, applied to the five tables and the two id columns.
* Moving the existing values of installations that use the bundled plugins, and demos that keep working.
* Removing the Terraform script `integrations/terraform/envs/portal/read_portal_config.py`: it reads the removed tables and already calls API routes that no longer exist.

Out of scope, for later steps of the vision:

* Choosing per Technical Asset between an existing resource (a path in a shared bucket, a database in a shared instance) and a new one (a bucket or instance per Data Product), and provisioning it.
* Several kinds of Target within one plugin, such as a shared bucket next to a bucket per Data Product. The decision has to leave room for it; see Room to grow.
* Importing existing resources automatically, and automating access.
* The AWS console sign-in template in `environments.context`. Every Technical Asset Type with the `aws` parent platform shares it behind one console link, and it decides how a person gets into AWS, so it belongs with automating access. Until then the column stays as it is, the one value outside the rule below.
* Which fields the create and edit forms ask, and which can change after creation.

## Decision Drivers

* An installation configures the bundled plugins without writing code.
* Each value has one owner, plugin code or the database, so a restart or an upgrade never overwrites a value an admin changed.
* No untyped JSON in the database.
* The portal team maintains only what is the same for every Technical Asset Type.
* Installations divide their infrastructure differently: by account, server, bucket, folder or database. A new way of dividing it must not need a change in the portal.
* Moving to the new tables must not lose values an installation relies on.

## Considered Options

* **Option 1: Keep the current tables** Leave the five tables, the two id columns and `environments.context` as they are.
* **Option 2: One table defined by the portal** One portal table with a row per Environment, Technical Asset Type and identifier. The portal cannot know the fields of every Technical Asset Type, so they go into a JSON column.
* **Option 3: Values outside the database** Each installation supplies its values in code (a subclass of the bundled plugin) or in deployment configuration, read at startup.
* **Option 4: Tables declared by the plugin** Each plugin declares a typed table for its per-environment values on a portal base class, the way plugins already declare their Environment Settings tables. The installation owns the rows and edits them in the portal.

## Decision Outcome

**Chosen option:** *Option 4: Tables declared by the plugin*. It lets an installation enter its own infrastructure without code, keeps the values typed, and gives each value one owner.

Each row of such a table is a **Target**: the name of a spot in the organisation's infrastructure where Technical Assets live. A Target can sit at any level, such as an account, server, bucket, folder, database or schema, and can be a different one in each Environment.

### The rule

| Information                                                                                                   | Same for every installation? | Fields depend on the Technical Asset Type? | Lives in                                           |
|---------------------------------------------------------------------------------------------------------------|------------------------------|--------------------------------------------|----------------------------------------------------|
| Shape of the values, templates, form fields, sensible defaults                                                | yes                          | yes                                        | plugin code                                        |
| Environments, Data Products, Technical Assets, the Environments of a Data Product                             | no                           | no                                         | portal tables, maintained by the portal team       |
| This installation's resources per Environment: buckets with ARN and KMS key, database servers, workspace URLs | no                           | yes                                        | a table the plugin declares on a portal base class |

Applied to today's model:

* `platforms` and `platform_services` are the same for every installation and already in plugin metadata: removed. The `parent_platform` label stays plugin metadata for grouping tiles.
* `platform_service_configs` and `env_platform_service_configs` become one typed table per plugin, with a row per Environment and Target.
* `env_platform_configs` values for Databricks and Snowflake move into their plugin's table.
* `platform_id` and `service_id` repeat the Technical Asset Type: removed.
* `environments.context` stays for now; see Scope.

### Example

An installation runs the stock S3 plugin in two Environments, each with a `datalake`, `ingress` and `egress` bucket. Names and class names below are illustrative.

The portal base class holds what is the same for every plugin, and the S3 plugin adds its own columns:

```python
class TechnicalAssetTypeTarget(Base, BaseORM):  # portal
    environment_id: UUID  # primary key, foreign key to environments
    target: str  # primary key
    is_default: bool


class S3Target(TechnicalAssetTypeTarget):  # S3 plugin
    bucket_name: str
    bucket_arn: str
    kms_key_arn: str
```

The installation's values are six rows in that table, two Environments times three Targets:

| environment     | target   | is_default | bucket_name       | kms_key_arn             |
|-----------------|----------|------------|-------------------|-------------------------|
| experimentation | datalake | true       | acme-datalake-exp | arn:aws:kms:…:key/fbc0… |
| experimentation | ingress  | false      | acme-ingress-exp  | arn:aws:kms:…:key/aad7… |
| …               | …        | …          | …                 | …                       |
| publishing      | egress   | false      | acme-egress-pub   | arn:aws:kms:…:key/f34e… |

An S3 Technical Asset stores only the Target `datalake` and its path. Its technical info `{bucket_arn}/{path}/*` is rendered from the row of each Environment, so when an admin rotates a KMS key, every Technical Asset on that bucket shows the new key and nothing else changes.

Other plugins use the same shape at another level: a PostgreSQL Target is a database server, a Snowflake Target an account or one database in it, a BigQuery Target a Google Cloud project. A database instance per Data Product needs no Target; its size and other settings are Environment Settings of the Technical Asset.

### Rules

* The primary key is `(environment_id, target)`: the same Target name exists once per Environment. `environment_id` is a foreign key to `environments`.
* A Technical Asset stores the name of its Target and its own part, such as a path, and never the full address. The name matches a row per Environment, so it cannot be a foreign key; the portal checks that it exists.
* Only the plugin turns a Target and a Technical Asset into an address. The portal knows the Environment, the Target name and the default, and never reads the plugin's columns.
* Each Environment has at most one default Target per Technical Asset Type. It is used when nobody picked one, such as for the console link of a Data Product or a database named after the Data Product. The first Target added in an Environment becomes the default, and an admin can change it.
* Targets hold no credentials. The PostgreSQL plugin keeps the host and port; `admin_user` and `admin_pwd` go, and belong with the provisioner.
* A default in plugin code prefills a new row once. Startup reads rows and never writes them, so a restart keeps every admin change.
* A change to the columns ships as a plugin migration (ADR-0024) that fills the new column's default once for existing rows.
* The create and edit forms only offer Targets that have a row for every Environment selected for the Data Product. A Technical Asset shows "not configured" for an Environment where its Target has no row; the default never replaces a Target that was picked.
* Admins list, add, edit and delete the rows of each Technical Asset Type in one generic admin screen, whose form the portal renders from the plugin's fields, like the Environment Settings form.
* Deleting a row that a Technical Asset uses is refused, and the response names those Technical Assets. Deleting the default is refused while the Environment has other Targets.
* Few installations fill the removed tables, so there is no generic migration: we move the values together with that installation. The release notes tell every installation to export its values before upgrading, enter them as Targets afterwards, and move any credentials to its provisioner. The seed files of the demos fill the new tables.
* This breaks API clients, such as the SDK, the CLI and provisioners, in one release. Everything under `/v2/configuration/platforms` and the `configs` and `platforms` routes under `/v2/configuration/environments` go, replaced by routes that list and edit the rows of a Technical Asset Type. Technical Assets stop sending and receiving `platform_id` and `service_id` when they are created, read or previewed.

### Room to grow

These are not built now, and adding them changes neither the primary key nor existing Targets:

* **Several kinds of Target in one plugin.** A plugin can add a column for the kind of Target, such as a shared bucket, a folder in a bucket, or a bucket per Data Product, and let the admin pick one. The columns the admin fills in then depend on the kind, and a Target has the same kind in every Environment.
* **Defaults based on a Domain, Data Product or Output Port.** The portal has one default per Environment. An optional link from a Target to a Domain, Data Product or Output Port can later pick a more specific default. Until then a plugin that needs this keeps the column in its own table: Databricks its workspace per Domain, Azure Blob its storage account per Domain.

### Confirmation

The implementation takes several pull requests within one release, so that new plugins never build on the removed tables:

1. The portal base class, the routes and the admin screen for Targets, with S3 as the first plugin.
2. The tables and migrations of the other bundled plugins, the filtered form options, the demo provisioners and the seed files.
3. Removing the five tables, the two id columns and the Terraform script once nothing reads them.

## Pros and Cons of the Options

### Option 1: Keep the current tables

* **Good, because** nothing changes for existing installations.
* **Bad, because** it keeps a complex model of five tables, of which the portal hardly uses the group level.
* **Bad, because** the values stay untyped JSON without an admin screen, so seed SQL is the only way to change them.

### Option 2: One table defined by the portal

* **Good, because** one table replaces five, and installations keep the bundled plugins.
* **Bad, because** the portal cannot type fields that each Technical Asset Type defines, so the JSON stays.
* **Bad, because** the portal team maintains a table whose content depends on every plugin.

### Option 3: Values outside the database

* **Good, because** nothing about an installation's infrastructure is stored in the portal.
* **Bad, because** every installation writes and deploys its own plugin package or configuration to change a bucket.
* **Bad, because** values cannot be edited in the portal; allowing it would store a value in two places, and a restart would overwrite the edit.

### Option 4: Tables declared by the plugin

* **Good, because** an installation enters its own buckets and servers in the portal and keeps the bundled plugins.
* **Good, because** the values are typed per Technical Asset Type and each has one owner.
* **Good, because** it reuses the pattern of Environment Settings: a plugin table on a portal base class, migrated by the plugin.
* **Good, because** the portal does not know at which level a Target sits, so a plugin can support other levels without a portal change.
* **Bad, because** every plugin with per-environment values maintains a table and its migrations.
* **Bad, because** the database cannot enforce the link from a Technical Asset to its Target; the portal has to.
* **Bad, because** a value shared by several Targets, such as a Snowflake login URL, is repeated on each of them.
* **Bad, because** it is a breaking change for API clients that read the platform routes or send `platform_id` and `service_id`.
