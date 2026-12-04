# ADR-0032 implementation reference

Code mechanics for [ADR-0032](../0032-per-environment-values-in-technical-asset-types.md). This file describes the code at the time of the decision and goes stale as the code changes.

## Plugin

* `TechnicalAssetPlugin` (`backend/app/technical_asset_configuration/base_schema.py`) gets a class attribute with the values per environment acronym, a typed model per plugin. `get_platform_options` returns its identifiers instead of reading `platform_service_configs`.
* `get_configuration`, the technical info and the access path read the values from the plugin instead of `env_platform_service_configs`. This covers the S3, Glue, Redshift, Databricks, Snowflake, Azure Blob and PostgreSQL plugins in `plugins/portal_plugins/`, and the Glue MCP tools.
* The Databricks and Snowflake `get_url` read their workspace or account values from the plugin instead of `env_platform_configs`. The AWS console link in `backend/app/core/aws/get_url.py` reads the role ARN template from the AWS plugins instead of `Environment.context`.
* `PluginRegistry._discover` (`backend/app/plugins/registry.py`) keys plugins by name, so two entry points with the same name overwrite each other in discovery order. It keeps the most derived class when one plugin subclasses another with the same name, and fails on any other duplicate name.
* `PlatformMetadata` keeps `parent_platform` for the tiles. The templates move from `platform_services` back to the plugin only.

## Database

* One Alembic migration drops `platforms`, `platform_services`, `platform_service_configs`, `env_platform_configs`, `env_platform_service_configs`, `data_outputs.platform_id`, `data_outputs.service_id` and `environments.context`.
* Before dropping, it loads the enabled plugins and compares every row with their declared values (environment acronym, Technical Asset Type, identifier and fields). It fails with the list of missing values and drops nothing.
* `PlatformServiceService.ensure_for_plugins` and its call in `backend/app/plugins/migrations.py` are removed.
* `backend/sample_data.sql` and `demo/*/portal_seed.sql` lose their inserts into these tables and columns.

## API

* Removed: the router in `backend/app/configuration/platforms/`, `backend/app/configuration/platform_service_configurations/`, and the `/configs`, `/{id}/configs`, `/{id}/platforms/...` and `/platforms/...` routes in `backend/app/configuration/environments/router.py`.
* `platform_id` and `service_id` go from `backend/app/data_products/technical_assets/schema_request.py` (including the validator that requires both), `schema_response.py`, and `RenderTechnicalAssetAccessPathRequest` in `backend/app/technical_asset_configuration/schema_request.py`. The lookup in `PluginService` (`backend/app/technical_asset_configuration/service.py`) that checks them goes too.
* The OpenAPI spec, the generated frontend API, the SDK (`sdk/`) and the CLI (`cli/go`) are regenerated through `scripts/precommit.sh`.

## Frontend

* The Technical Asset form (`frontend/src/components/data-products/technical-asset-form/`), `technical-asset-create-form.ts`, `technical-asset-type.helper.ts` and the data product actions stop sending and reading the platform and service ids.
* The identifier dropdown only lists identifiers declared for every Environment of the Data Product. The Technical Asset page shows "not configured" for an Environment without a value.

## Demo

* The provisioners in `demo/basic/provisioner/` and `demo/agents/provisioner/` stop fetching platform service configurations to look up ids.

## Release notes

* Mark the release as breaking. List the removed routes and fields, and show how an installation moves its rows into a subclass of the bundled plugin.
