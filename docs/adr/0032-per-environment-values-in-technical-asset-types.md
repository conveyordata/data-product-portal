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
* An upgrade that moves each installation's existing values without manual work, and demos that keep working.
* Removing the Terraform script `integrations/terraform/envs/portal/read_portal_config.py`: it reads the removed tables and already calls API routes that no longer exist.

Out of scope, for later steps of the vision:

* Choosing per Technical Asset between an existing resource (a path in a shared bucket, a database in a shared instance) and a new one (a bucket or instance per Data Product), and provisioning it.
* Importing existing resources automatically, and automating access.
* The AWS console sign-in template in `environments.context`. Every Technical Asset Type with the `aws` parent platform shares it behind one console link, and it decides how a person gets into AWS, so it belongs with automating access. Until then the column stays as it is, the one value outside the rule below.
* Which fields the create and edit forms ask, and which can change after creation.

## Decision Drivers

* An installation configures the bundled plugins without writing code.
* Each value is stored in exactly one place, so a restart or an upgrade never overwrites a value an admin changed.
* No untyped JSON in the database.
* The portal team maintains only what is the same for every Technical Asset Type.
* Upgrading must not lose values an installation relies on.

## Considered Options

* **Option 1: Keep the current tables** Leave the five tables, the two id columns and `environments.context` as they are.
* **Option 2: One table defined by the portal** One portal table with a row per Environment, Technical Asset Type and identifier. The portal cannot know the fields of every Technical Asset Type, so they go into a JSON column.
* **Option 3: Values outside the database** Each installation supplies its values in code (a subclass of the bundled plugin) or in deployment configuration, read at startup.
* **Option 4: Tables declared by the plugin** Each plugin declares a typed table for its per-environment values on a portal base class, the way plugins already declare their Environment Settings tables. The installation owns the rows and edits them in the portal.

## Decision Outcome

**Chosen option:** *Option 4: Tables declared by the plugin*. It lets an installation enter its own infrastructure without code, keeps the values typed, and stores each value in one place.

### The rule

| Information                                                                                                   | Same for every installation? | Fields depend on the Technical Asset Type? | Lives in                                           |
|---------------------------------------------------------------------------------------------------------------|------------------------------|--------------------------------------------|----------------------------------------------------|
| Shape of the values, templates, form fields, sensible defaults                                                | yes                          | yes                                        | plugin code                                        |
| Environments, Data Products, Technical Assets, the Environments of a Data Product                             | no                           | no                                         | portal tables, maintained by the portal team       |
| This installation's resources per Environment: buckets with ARN and KMS key, database servers, workspace URLs | no                           | yes                                        | a table the plugin declares on a portal base class |

Applied to today's model:

* `platforms` and `platform_services` are the same for every installation and already in plugin metadata: removed. The `parent_platform` label stays plugin metadata for grouping tiles.
* `platform_service_configs` and `env_platform_service_configs` become one typed table per plugin, with a row per Environment and identifier.
* `env_platform_configs` values for Databricks and Snowflake move into their plugin's table.
* `platform_id` and `service_id` repeat the Technical Asset Type: removed.
* `environments.context` stays for now; see Scope.

### Example

An installation runs the stock S3 plugin in two Environments, each with a `datalake`, `ingress` and `egress` bucket. Names and class names below are illustrative.

The S3 plugin declares the shape and the table, on a portal base class that holds the Environment and the identifier:

```python
class S3Bucket(TechnicalAssetTypeEnvironmentValue):
    bucket_name: str
    bucket_arn: str
    kms_key_arn: str
    is_default: bool = False
```

The installation's values are six rows in that table, two Environments times three buckets:

| environment     | identifier | bucket_name       | kms_key_arn             | is_default |
|-----------------|------------|-------------------|-------------------------|------------|
| experimentation | datalake   | acme-datalake-exp | arn:aws:kms:…:key/fbc0… | true       |
| experimentation | ingress    | acme-ingress-exp  | arn:aws:kms:…:key/aad7… | false      |
| …               | …          | …                 | …                       | …          |
| publishing      | egress     | acme-egress-pub   | arn:aws:kms:…:key/f34e… | false      |

An S3 Technical Asset stores only the identifier `datalake` and its path. Its technical info `{bucket_arn}/{path}/*` is rendered from the row of each Environment, so when an admin rotates a KMS key, every Technical Asset on that bucket shows the new key and nothing else changes.

The same table shape serves a database plugin: its rows are the database servers per Environment that Technical Assets create a database in. A database instance per Data Product needs no row; its size and other settings are Environment Settings of the Technical Asset.

### Rules

* A default in plugin code prefills a new row once. Startup reads rows and never writes them, so a restart keeps every admin change.
* A change to the columns ships as a plugin migration (ADR-0024) that fills the new column's default once for existing rows.
* Values are keyed by Environment, like Environment Settings.
* The create and edit forms only offer identifiers that have a row for every Environment selected for the Data Product. A Technical Asset shows "not configured" for an Environment without a row.
* Admins list, add, edit and delete the rows of each Technical Asset Type in one generic admin screen, whose form the portal renders from the plugin's fields, like the Environment Settings form.
* Deleting a row that a Technical Asset uses is refused, and the response names those Technical Assets.
* The upgrade migration moves every entry of the removed JSON tables into the plugin tables and fails, listing the entries, when an entry does not fit the plugin's columns. The seed files of the demos fill the new tables.
* This breaks API clients, such as the SDK, the CLI and provisioners, in one release. Everything under `/v2/configuration/platforms` and the `configs` and `platforms` routes under `/v2/configuration/environments` go, replaced by routes that list and edit the rows of a Technical Asset Type. Technical Assets stop sending and receiving `platform_id` and `service_id` when they are created, read or previewed.

### Confirmation

The implementation adds the portal base class, the routes and the admin screen for these tables, gives the bundled plugins their tables and migrations, moves the existing values in the upgrade migration, removes the five tables, the two id columns and the Terraform script, filters the form options, and regenerates the SDK and CLI. The demo provisioners and seed files change in the same pull request.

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
* **Good, because** the values are typed per Technical Asset Type and each is stored in one place.
* **Good, because** it reuses the pattern of Environment Settings: a plugin table on a portal base class, migrated by the plugin.
* **Bad, because** every plugin with per-environment values maintains a table and its migrations.
* **Bad, because** it is a breaking change for API clients that read the platform routes or send `platform_id` and `service_id`.
