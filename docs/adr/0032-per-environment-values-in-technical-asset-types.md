# Technical Asset Types declare their per-environment values in code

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

On top of that, `environments.context` holds the AWS role ARN template for the AWS console link.

So one S3 bucket is described in four places: its name in the options list, its ARN and KMS key in a JSON list per Environment, an AWS document per Environment that nothing reads, and the plugin that uses them. The tables have no admin screen and no write endpoint; seed SQL fills them. Provisioners match Technical Assets on the Technical Asset Type and keep their own copy of the infrastructure values, so they do not read these tables either. Meanwhile plugins already declare per-environment defaults for Environment Settings in Python, keyed by environment acronym.

Where should a Technical Asset Type keep the values that differ per Environment but are shared by all its Technical Assets?

## Decision Drivers

* One source of truth for a Technical Asset Type: the plugin.
* No untyped JSON in the database.
* A simpler data model with fewer concepts to explain.
* An installation with its own infrastructure must be able to declare its own values without changing the portal.
* Upgrading must not silently lose values an installation relies on.

## Considered Options

* **Option 1: Keep the current tables** Leave the five tables, the two id columns and `environments.context` as they are.
* **Option 2: One table defined by the portal** The portal replaces the five tables with one table of its own, with a row per Environment, Technical Asset Type and identifier. The portal owns its columns, so it cannot know the fields of every Technical Asset Type: a bucket has an ARN and a KMS key, a database server a host and a port. Those fields go into a JSON column. This differs from the Environment Settings tables, which each plugin declares itself and which hold the settings of one Technical Asset.
* **Option 3: A deployment configuration file** The portal reads the values from a file mounted next to it, with a section per Technical Asset Type and Environment.
* **Option 4: Values in the plugin's Python code** The plugin class lists, per environment acronym, the identifiers its Technical Assets can choose from and the typed values behind each identifier. The portal reads them from the plugin, the way it reads the defaults of Environment Settings, and stores none of them. The five tables, the two id columns and `environments.context` are removed.

## Decision Outcome

**Chosen option:** *Option 4: Values in the plugin's Python code*. The plugin is already where a Technical Asset Type is defined, and it already declares per-environment defaults the same way. The values change when infrastructure changes, which is a deployment, not something users edit in the portal. The cost is that every installation ships its own plugin package, also one that only runs the bundled plugins today.

### Example

Today an S3 Technical Asset `orders` with bucket `datalake` and path `sales/orders` gets its technical info from:

| Where | What it holds |
| --- | --- |
| `platform_service_configs`, row for S3 | `["datalake", "ingress", "egress"]` |
| `env_platform_service_configs`, one row per Environment | `[{"identifier": "datalake", "bucket_arn": "arn:aws:s3:::acme-datalake-dev", "kms_key_arn": "…"}, …]` |
| `env_platform_configs`, AWS row per Environment | account and region, read by nothing |
| `environments.context` | the AWS role ARN template |
| `data_outputs` | `platform_id` of AWS, `service_id` of S3 |

After this decision three parties each write one part. Attribute and class names are illustrative.

The portal defines the base class that every value inherits from. The form lists the `identifier`s. This class exists today as `BaseEnvironmentPlatformServiceConfigurationDetail`.

```python
class EnvironmentValue(ORMModel):
    identifier: str
```

The bundled S3 plugin defines which fields one bucket has, and declares that it expects a list of them per Environment. These are the fields of today's `AWSS3Config`, moved into the plugin. Its own values are the demo buckets that the seed SQL fills today, so the demo keeps working; an installation replaces them.

```python
class S3Bucket(EnvironmentValue):
    bucket_name: str
    bucket_arn: str
    kms_key_arn: str
    is_default: bool


class S3TechnicalAssetConfiguration(TechnicalAssetPlugin):
    environment_values: ClassVar[dict[str, list[S3Bucket]]] = DEMO_BUCKETS
```

The installation writes a subclass with its own values, keeps the plugin name and registers it as a plugin in its own package:

```python
class AcmeS3(S3TechnicalAssetConfiguration):
    environment_values = {
        "dev": [
            S3Bucket(identifier="datalake", bucket_name="acme-datalake-dev",
                     bucket_arn="arn:aws:s3:::acme-datalake-dev", kms_key_arn="…", is_default=True),
        ],
        "prd": [
            S3Bucket(identifier="datalake", bucket_name="acme-datalake-prd",
                     bucket_arn="arn:aws:s3:::acme-datalake-prd", kms_key_arn="…", is_default=True),
        ],
    }
```

The form offers `datalake` as a bucket, and the technical info template `{bucket_arn}/{suffix}/{path}/*` renders `arn:aws:s3:::acme-datalake-dev/sales/orders/*` in development.

### Rules

* Values are keyed by environment acronym, like the defaults of Environment Settings.
* When two installed plugins share a plugin name and one subclasses the other, the portal uses the subclass; any other duplicate plugin name fails at startup. Existing Technical Assets keep their Technical Asset Type, so no asset data migrates.
* The upgrade compares every row of the removed tables with the values the installed plugins declare. If a value is missing, the migration fails and lists it. Otherwise it drops the tables. The release notes explain how to move the values into a plugin.
* The create and edit forms only offer identifiers that are declared for every Environment selected for the Data Product. A Technical Asset shows "not configured" for an Environment without a value. A missing value does not stop the portal from starting.
* The `parent_platform` label stays plugin metadata. It groups the tiles in the form and shares a console link, and needs no table.
* This breaks API clients, such as the SDK, the CLI and provisioners, in one release. They can no longer read platforms or the platform configurations per Environment through the API, because those routes go: everything under `/v2/configuration/platforms`, and the `configs` and `platforms` routes under `/v2/configuration/environments`. They also stop sending and receiving `platform_id` and `service_id` when they create, read or preview a Technical Asset, because the Technical Asset Type alone identifies what it is.

### Confirmation

The implementation moves the values of the bundled plugins into their classes, removes the five tables, the two id columns and `environments.context` behind the upgrade check, filters the form options, and regenerates the SDK and CLI. The demo provisioners and seed files change in the same pull request. The Terraform exporter in `integrations/` already calls removed routes and is out of scope.

## Pros and Cons of the Options

### Option 1: Keep the current tables

* **Good, because** nothing changes for existing installations.
* **Bad, because** it keeps a complex data model of five tables, of which the portal hardly uses the group level.
* **Bad, because** every Technical Asset Type stays described twice, once in its plugin and once in the database.
* **Bad, because** the values stay untyped JSON without an admin screen, so seed SQL is the only way to change them.

### Option 2: One table defined by the portal

* **Good, because** one table replaces five.
* **Good, because** values can change without a new plugin release, and an installation can keep running the bundled plugins unchanged.
* **Bad, because** the portal cannot type fields that each Technical Asset Type defines, so the JSON stays.
* **Bad, because** it keeps a second place, next to the plugin, that defines a Technical Asset Type.

### Option 3: A deployment configuration file

* **Good, because** values change without a new plugin release.
* **Good, because** an installation can keep running the bundled plugins unchanged.
* **Bad, because** it adds a file format, a loader and its validation next to the plugin code that already declares per-environment defaults.
* **Bad, because** a mistake in the file shows up at runtime, not when the plugin loads.

### Option 4: Values in the plugin's Python code

* **Good, because** the plugin is the single place that defines a Technical Asset Type, including its values per Environment.
* **Good, because** the values are typed and checked when the plugin loads.
* **Good, because** five tables, two id columns and an environment column disappear.
* **Bad, because** every installation must write and maintain its own plugin package, with a subclass of each bundled plugin it uses. An installation that runs the bundled plugins unchanged today, and only fills the platform tables through seed SQL, now has to build, version and deploy that package.
* **Bad, because** changing a value means releasing and deploying that plugin.
* **Bad, because** it is a breaking change for API clients that read the platform routes or send `platform_id` and `service_id`.
