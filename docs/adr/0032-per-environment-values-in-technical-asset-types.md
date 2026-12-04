# Technical Asset Types declare their per-environment values in code

## Context and Problem Statement

A Technical Asset Type is an installed plugin (ADR-0024). Next to the plugin, the portal still keeps five tables from before the plugin system:

* `platforms` and `platform_services` are a database copy of the plugin's name, its group label (`parent_platform`) and its templates. They are created from plugin metadata at startup. Technical Assets point to them with `platform_id` and `service_id`, which repeat the Technical Asset Type that the configuration already stores.
* `platform_service_configs` holds the options a Technical Asset Type offers in its form, such as the buckets an S3 Technical Asset can live in.
* `env_platform_service_configs` holds, per Environment and Technical Asset Type, the details behind each option, such as a bucket's ARN and KMS key. The technical info and access path of a Technical Asset are rendered from it. Its identifiers are the same list as the options.
* `env_platform_configs` holds, per Environment and group, settings such as an AWS account or a Databricks workspace URL. Only the Databricks and Snowflake console links read it, and each of those groups has one Technical Asset Type.

`environments.context` holds an AWS role ARN template for the AWS console link.

All of these are stored as JSON, filled by seed SQL, and have no admin screen or write endpoint. The grouping carries no data that a single Technical Asset Type does not own. Plugins already declare per-environment defaults for Environment Settings in Python, keyed by environment acronym. Provisioners match Technical Assets on the Technical Asset Type and keep their own copy of the infrastructure values, so they do not read these tables.

Where should a Technical Asset Type keep the values that differ per Environment but are shared by all its Technical Assets?

## Decision Drivers

* One source of truth for a Technical Asset Type: the plugin.
* No untyped JSON in the database.
* A simpler data model with fewer concepts to explain.
* An installation with its own infrastructure must be able to declare its own values without changing the portal.
* Upgrading must not silently lose values an installation relies on.

## Considered Options

* **Option 1: Keep the current tables** Leave the five tables, the id fields and `environments.context` as they are.
* **Option 2: One typed table per Technical Asset Type** Replace the JSON tables with a typed table per plugin, one row per Environment and identifier.
* **Option 3: A deployment configuration file** Read the values from a file mounted next to the portal.
* **Option 4: Values in the plugin's Python code** Each Technical Asset Type declares its values per Environment in its plugin class. The five tables, `platform_id`, `service_id` and `environments.context` are removed.

## Decision Outcome

**Chosen option:** *Option 4: Values in the plugin's Python code*. The plugin is already where a Technical Asset Type is defined, and it already declares per-environment defaults the same way. The values change when infrastructure changes, which is a deployment, not something users edit in the portal. The cost is that every installation now ships its own plugin package, also one that only runs the bundled plugins today.

* Values are keyed by environment acronym, like the defaults of Environment Settings.
* An installation declares its own values by subclassing the bundled plugin and keeping its plugin name. `ENABLED_PLUGINS` picks which one is used. Existing Technical Assets keep their Technical Asset Type, so no asset data migrates.
* The upgrade compares every row of the removed tables with the values the installed plugins declare. If a value is missing, the migration fails and lists it. Otherwise it drops the tables. The release notes explain how to move the values into a plugin.
* The create and edit forms only offer identifiers that are declared for every Environment of the Data Product. A Technical Asset shows "not configured" for an Environment without a value. A missing value does not stop the portal from starting.
* The `parent_platform` label stays plugin metadata. It groups the tiles in the form and shares a console link, and needs no table.
* This is one breaking release. The `/v2/configuration/platforms` routes, the environment configuration routes under `/v2/configuration/environments`, and `platform_id` and `service_id` in the Technical Asset create request, its response and the access path preview request are removed. The SDK and CLI are regenerated.

### Confirmation

The implementation removes the five tables, the two id columns and `environments.context`, moves the values of the bundled plugins into their classes, adds the upgrade check, filters the form options, and updates the demo provisioners, seed files, SDK and CLI in the same pull request. The details are in [the implementation reference](reference/0032-per-environment-values-in-technical-asset-types-implementation.md). The Terraform exporter in `integrations/` already calls removed routes and is out of scope.

## Pros and Cons of the Options

### Option 1: Keep the current tables

* **Good, because** nothing changes for existing installations.
* **Bad, because** every Technical Asset Type stays described twice, once in its plugin and once in the database.
* **Bad, because** the values stay untyped JSON without an admin screen, so seed SQL is the only way to change them.

### Option 2: One typed table per Technical Asset Type

* **Good, because** the values are typed and can be edited at runtime.
* **Good, because** an installation can keep running the bundled plugins unchanged.
* **Bad, because** every plugin needs a table and a migration for values nobody edits in the portal.
* **Bad, because** it keeps a second place, next to the plugin, that defines a Technical Asset Type.

### Option 3: A deployment configuration file

* **Good, because** values change without a new plugin release.
* **Good, because** an installation can keep running the bundled plugins unchanged.
* **Bad, because** it adds a file format, a loader and its validation next to the plugin code that already declares per-environment defaults.
* **Bad, because** a mistake in the file shows up at runtime, not when the plugin is built.

### Option 4: Values in the plugin's Python code

* **Good, because** the plugin is the single place that defines a Technical Asset Type, including its values per Environment.
* **Good, because** the values are typed and checked when the plugin loads.
* **Good, because** five tables, two id fields and an environment column disappear.
* **Bad, because** every installation must write and maintain its own plugin package, with a subclass of each bundled plugin it uses. An installation that runs the bundled plugins unchanged today, and only fills the platform tables through seed SQL, now has to build, version and deploy that package.
* **Bad, because** changing a value means releasing and deploying that plugin.
* **Bad, because** it is a breaking change for API clients that read the platform routes or send `platform_id` and `service_id`.
