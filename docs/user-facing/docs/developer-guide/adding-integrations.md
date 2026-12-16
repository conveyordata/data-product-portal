import Tabs from '@theme/Tabs';
import TabItem from '@theme/TabItem';

# Adding Integrations to the Data Product Portal

**Warning**: Installations older than portal 0.7.3 must upgrade to 0.7.3 before moving to 0.8.0, because the technical asset tables changed and the older migration logic is gone; see the [release notes](../release-notes.md).

**Warning**: Provisioners must switch their technical asset imports from `sdk.api_client.models` to `sdk.plugins`, because plugin classes are no longer known when the API is generated; see the [release notes](../release-notes.md).

Your data products live on real infrastructure: a database in Glue, a bucket in S3, a repository in GitHub. Integrations connect the portal to those tools. They let a data product owner register the resources their product owns, and they give everyone a quick link from the data product page to the tool itself.

The portal ships with a set of integrations out of the box (see [Integrations](./integrations.md)). If the component or service you use isn't among them, you can write your own as a plugin. A plugin is a small Python package that you install next to the portal. The portal picks it up when it starts, so you don't have to change the portal's code or maintain a fork of it.


This guide uses the [Glue plugin](https://github.com/conveyordata/data-product-portal/tree/main/plugins/portal_plugins/glue) as its running example. With it, a data product owner registers a Glue database as a [technical asset](../concepts/technical-assets.md) of their product. It lives in its own package, [`plugins/`](https://github.com/conveyordata/data-product-portal/tree/main/plugins), and registers itself the same way this guide describes, so it's the best place to see complete, working code. Because it sits in the portal's own repository, it doesn't list `data-product-portal` as a dependency: the portal's backend installs it as a local package, so its imports resolve there. Your plugin lives in its own repository, so it does need the dependency.

## Step 1: Install the portal package

Building a plugin starts with installing the `data-product-portal` package from PyPI. It is published with every release since 0.8.0 and contains everything you need to build a plugin, and more: the base class your plugin extends, the building blocks for forms, and access to the portal's environments and platforms.

Always use the same version as the portal you run. If your portal runs 0.8.0, install 0.8.0. The portal image already contains this package, so a matching version means nothing gets replaced when your plugin is installed into it later.

Create a new project and add the package:

<Tabs groupId="package-manager">
<TabItem value="poetry" label="Poetry">

```bash
poetry new my-portal-plugins
cd my-portal-plugins
poetry add "data-product-portal==0.8.0"
```

</TabItem>
<TabItem value="uv" label="uv">

```bash
uv init --lib my-portal-plugins
cd my-portal-plugins
uv add "data-product-portal==0.8.0"
```

</TabItem>
<TabItem value="setuptools" label="setuptools">

List it in `install_requires` in your `setup.py`, and install it into your environment:

```bash
pip install "data-product-portal==0.8.0"
```

</TabItem>
</Tabs>

A plugin package can hold one plugin or several. Each one gets its own folder:

```
my_portal_plugins/
└── glue/
    ├── schema.py        # the plugin class
    ├── model.py         # the database table
    ├── glue-logo.svg    # the icon shown in the portal
    └── versions/        # database migrations
        └── glue_0001_baseline.py
```

## Step 2: Write your plugin

Every plugin is a Python class that extends `TechnicalAssetPlugin`. The class tells the portal what the plugin is called, how it looks in the portal, what a data product owner fills in, and where that gets stored.
The [Glue plugin's `schema.py`](https://github.com/conveyordata/data-product-portal/blob/main/plugins/portal_plugins/glue/schema.py) has the full code. Its outline looks like this:

```python
class GlueTechnicalAssetConfiguration(TechnicalAssetPlugin):
    name: ClassVar[str] = "GlueTechnicalAssetConfiguration"

    # the values the owner fills in, these are handpicked for Glue so yours will look different.
    database: str
    table: str = "*"

    # This is platform metadata, that helps the portal show the plugin in the right place.
    _platform_metadata = PlatformMetadata(display_name="Glue", parent_platform="aws", ...)

    class Meta:
        orm_model = GlueModel  # the table that stores the values

    @classmethod
    def get_ui_metadata(cls, db):
        # describe the form: one UIElementMetadata per field

    def validate_configuration(self, context, db):
        # raise an error if the input isn't acceptable

    def get_configuration(self, configs):
        # pick the settings that belong to this asset
```

The sections below go through this outline one part at a time, in the order you'd build it.

### The name and the tile

`name` identifies your plugin. It has to be unique among all plugins in your portal, and you'll use it again when you enable the plugin in step 4.

`_platform_metadata` describes how your plugin looks in the portal. Every plugin shows up as a tile in the technical asset creation form, and these are the settings you'll use most:

- `display_name` is the label on the tile, such as "Glue".
- `icon_name` and `icon_package` point to the tile's icon. Every plugin brings its own icon: put the SVG file in your plugin's folder, set `icon_name` to the file name, and set `icon_package` to the Python package that holds it, for example `my_portal_plugins.glue`. The portal reads the file from your package.
- `parent_platform` groups the tile under another one. Glue appears under AWS. A child platform has no tile of its own on the data product page: clicking the parent tile uses the `get_url` its children implement. All children of one parent that implement `get_url` must share the same function, as the AWS plugins do with `get_url = classmethod(get_aws_plugin_url)`. Otherwise the portal refuses to open the parent tile and names the plugins that differ.
- `platform_key` links the plugin to its platform service, explained in [the platform and platform service](#the-platform-and-platform-service).
- `has_environments` decides what happens when someone clicks the tile on the data product page. When it's on, they first pick an environment, such as development or production, and `get_url` receives it. When it's off, the tile opens the link straight away. It's on by default.
- `show_in_form` decides whether the plugin appears in the form for creating a technical asset. It's on by default.
- `shareable` decides whether technical assets of this type can be linked to an Output Port. When it's off, the portal refuses new links and approvals of pending ones, and producers see that the type isn't shareable. Links that already exist stay. It's on by default.

If you override `get_url`, the tile opens a link, for example to the resource in its own tool.

Those are the only parts every plugin needs. A plugin that only has a name, a tile and `get_url` adds a link from the data product page to another tool. Set `show_in_form=False` and `has_environments=False` for that, and skip the rest of this step. The [GitHub plugin](https://github.com/conveyordata/data-product-portal/blob/main/backend/app/technical_asset_configuration/github/schema.py) works like this.

### The platform and platform service

When a data product owner creates a Glue technical asset, they pick a database from a dropdown. That list has to come from somewhere, and the right AWS account for each environment too. The portal keeps this information in three places:

- A platform is a technology vendor or cloud provider, such as AWS, Azure, Databricks or Snowflake.
- A platform service is one service of a platform, such as S3 or Glue on AWS. It holds the list of options your form offers, for example `["datalake", "ingress", "egress"]`. It also holds `result_string_template`, which turns what the owner filled in into the name everyone sees, such as `{bucket}/{path}` for S3. The names between braces are your plugin's fields. The portal also passes three objects to every template: `technical_asset`, `data_product` and `domain`. A template reads them with a dot, for example `{technical_asset.namespace}`, `{data_product.namespace}` or `{domain.namespace}`. Prefer `{domain.namespace}` over `{domain.name}` for anything that names a resource: the namespace never changes, the name can. If your plugin has a field called `technical_asset`, `data_product` or `domain`, the template gets your field instead of the portal's object. The Azure Blob plugin has a `domain` field, so `{domain}` in its templates is that field, and `{domain.namespace}` doesn't work there. `technical_info_template` does the same once per environment, and can also use `{environment}`, the environment's acronym.
- An environment is a stage such as development or production. Per environment it contains the settings that differ, such as the AWS account and region, or which real bucket belongs to each option. They're linked to an option through its `identifier`.


Your plugin uses this in two places. `get_platform_options` reads the list of options, to fill a dropdown in your form. `get_configuration` gets the settings of the chosen environment, and returns the entry that belongs to this asset, usually the one whose `identifier` matches what the owner picked. The portal already knows the format of these environment settings for the platforms it supports, such as `AWSGlueConfig` for Glue. A plugin for another tool can reuse one of them, or do without environment settings: then skip `get_configuration` and the per-environment rows below.

You don't create the platform and platform service yourself. Declare the templates in `_platform_metadata`, and on every deploy the portal adds the platform, the platform service and an empty list of options, or updates the templates if they already exist:

```python
_platform_metadata = PlatformMetadata(
    display_name="Glue",
    platform_key="glue",
    parent_platform="aws",
    result_string_template="{database}__{database_suffix}.{table}",
    technical_info_template="{database}__{database_suffix}.{table}",
    ...
)
```

`technical_info_template` is optional and falls back to `result_string_template`. The platform is named after `parent_platform`, or after `platform_key` when the plugin has no parent, and the platform service after `platform_key`. A plugin without `result_string_template` gets none of these rows, which is right for a plugin that only adds a link.

Admins still fill in, with SQL for now, the settings only they know: for example which S3 buckets the form offers (`["datalake", "ingress"]`), or which AWS account and region each environment uses. The portal never overwrites these:

| Table                          | What goes in it                                        | Needed for a plugin with a form               |
|--------------------------------|--------------------------------------------------------|-----------------------------------------------|
| `platform_service_configs`     | The list of options, such as `["datalake", "ingress"]` | The portal starts it as `'[]'`                |
| `env_platform_configs`         | Platform settings per environment                      | Only if your plugin uses environment settings |
| `env_platform_service_configs` | Platform service settings per environment              | Only if your plugin uses environment settings |

The demo seed file [`demo/basic/portal_seed.sql`](https://github.com/conveyordata/data-product-portal/blob/main/demo/basic/portal_seed.sql) has complete examples, including the settings per environment.

### Environment setup

Every Data Product needs at least one environment, even if its integrations do not use environment-specific configuration. Creating Environment catalogue entries currently requires SQL; the Environments settings table can mark existing entries as global defaults but cannot create them.

For an installation without environments, create an entry before creating Data Products or upgrading existing ones:

```sql
INSERT INTO environments (id, name, acronym, context, is_default, is_global)
VALUES (gen_random_uuid(), 'Development', 'dev', '', FALSE, TRUE);
```

This example sets `dev` as a global default for new Data Products. It does not create infrastructure or configure platform credentials; add any integration-specific settings described above separately. Data Product creation without `environment_ids` requires at least one global environment. Alternatively, callers can explicitly select existing Environment IDs.

The upgrade copies each existing Data Product's legacy Domain environment selection, or the global defaults when its Domain had no selection. It refuses to continue if any Data Product would have no declared environments. Before retrying the migration, configure a global default or a legacy Domain selection. Changing defaults after the upgrade does not change saved Data Product environments.

### The fields and the form

The fields, `database` and `table` for Glue, are what a data product owner fills in for one technical asset. You pick them for your own tool.

`get_ui_metadata` describes the form that asks for them. Each field in the form is one `UIElementMetadata`: a dropdown, a text box, a checkbox or a set of radio buttons, and it can depend on the value of another field. The portal draws the form for you, so you never write frontend code. A dropdown filled with the platform service's options looks like this:

```python
UIElementMetadata(
    name="database",
    label="Database",
    type=UIElementType.Select,
    required=True,
    select=UIElementSelect(options=cls.get_platform_options(db)),
)
```

The Glue plugin also uses a text field, radio buttons and a field that only appears for one of those radio choices, so it's a good place to see the other types.

`validate_configuration` runs when a technical asset with the default technical mapping is created. Raise an error there when the input isn't acceptable. It's optional: by default it accepts everything. Its `context` holds the technical asset (`id`, `namespace` and `technical_mapping`), the data product (`id`, `name`, `namespace`, `description`, `type`, `status`) and its `domain` (`id`, `name`, `namespace`, `description`). The technical asset's `id` is empty here and in the form preview, because the technical asset doesn't exist yet. Glue, for example, only accepts databases that start with `context.data_product.namespace`. You can also override `render_template` if the name built from `result_string_template` needs some cleaning up. It gets the same context as the keyword argument `plugin_context`, so pass it on to `super().render_template`.

By default, shared plugin fields are fixed after creation. To let owners change a field later, annotate it with `Editable` from `app.technical_asset_configuration.base_schema`:

```python
from typing import Annotated

from app.technical_asset_configuration.base_schema import Editable

class MyPlugin(TechnicalAssetPlugin):
    path: str
    feature_enabled: Annotated[bool, Editable] = False
```

The portal enforces editability from the model annotation and sets `editable` in the plugin's UI metadata automatically. Editable shared fields appear together with per-environment settings on the technical asset's Settings tab and edit form, backed by `PUT /api/v2/data_products/{data_product_id}/technical_assets/{id}/configuration` and `POST /api/v2/data_products/{data_product_id}/technical_assets/{id}/configuration/validate`. Non-editable fields stay disabled in the UI and cannot be changed through the API. Normal Pydantic validators on the plugin class run on every update, while `validate_configuration` runs on create only; only fields annotated with `Editable` are written back to the database on update.

### The database table

The values an owner fills in are stored in a table that belongs to your plugin. You describe it as a SQLAlchemy model in `model.py`, with one column per field, and point to it from `Meta.orm_model` in your plugin class. The model extends `BaseTechnicalAssetConfiguration`, which links each row to the portal's own record of the technical asset. Set `polymorphic_identity` to the plugin's `name`, so the portal knows which plugin a row belongs to:

```python
class GlueModel(BaseTechnicalAssetConfiguration):
    __tablename__ = "glue_technical_asset_configurations"
    __mapper_args__ = {"polymorphic_identity": "GlueTechnicalAssetConfiguration"}

    database: Mapped[str] = mapped_column(String, nullable=True)
    table: Mapped[str] = mapped_column(String, nullable=True)
```

The Glue plugin's [`model.py`](https://github.com/conveyordata/data-product-portal/blob/main/plugins/portal_plugins/glue/model.py) is the complete version.

### Migrations

The model describes the table, but something still has to create it in the database. That is what a migration does. The portal uses [Alembic](https://alembic.sqlalchemy.org/) for this, and runs your plugin's migrations together with its own every time it's deployed.

Put your migrations in a `versions/` folder next to the file with your plugin class. The portal looks for that folder automatically. Write the first migration by hand; Alembic can't generate it for you here. Copying the [Glue baseline migration](https://github.com/conveyordata/data-product-portal/blob/main/plugins/portal_plugins/glue/versions/glue_0001_baseline.py) and changing the columns is the easiest start. Its core is:

```python
revision = "glue_0001_baseline"
down_revision = None
depends_on = "5477aa0d86f0"

def upgrade():
    op.create_table(
        "glue_technical_asset_configurations",
        sa.Column("id", UUID, sa.ForeignKey("data_output_configurations.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("database", sa.String()),
        ...
    )
```

A few things to keep in mind:

- The `id` column is mandatory and is linked to the technical asset table via `data_output_configurations.id`.
- Start each revision id with your plugin's name, like `glue_0001_baseline`. The portal and all plugins share one list of applied migrations, so ids have to be unique across all of them.
- The first migration has `down_revision = None` and `depends_on = "5477aa0d86f0"`, the portal migration that created `data_output_configurations`, so your table is created after the table it points at. Each later migration points to the one before it.
- When you add or change a field later, add a new migration to the same folder. It can also move or fill in existing data.
- Only change your own tables. A migration is replayed on every new database against the portal's latest tables, so one that writes to a portal table, such as `platform_services`, breaks as soon as the portal changes that table. Your platform service comes from `_platform_metadata` instead, see [the platform and platform service](#the-platform-and-platform-service).
- The one part of the portal your tables may point at is `data_output_configurations.id`, through the mandatory `id` column. The portal keeps that column stable for plugins.

To try your migrations before you ship them, run `python -m app.db_tool migrate` against a local database. It brings the portal and every installed plugin up to date in one go.

If you ever uninstall a plugin, its table stays in the database. The migration step will then stop with an error, because it finds migrations for a plugin that is no longer there. Reinstall the plugin, or remove its rows from the `alembic_version` table if you don't need its history anymore. The migration step also stops while technical assets of that plugin still exist, because the portal can't load them without it. Delete those technical assets first.

### Settings per environment

Some fields could differ per environment, for example, the size of a database in `development` and `production`. Mark them by moving them out of the plugin class into a second model and schema. Every other field keeps one value for the whole technical asset. A per-environment field holds exactly one value for each environment of the Data Product. There is no base value and no inheritance. The [PostgreSQL plugin](https://github.com/conveyordata/data-product-portal/tree/main/plugins/portal_plugins/postgresql) is an example.

The model extends `BaseTechnicalAssetEnvironmentConfiguration`, which adds the `configuration_id` and `environment_id` primary key columns. The schema points to it from `Meta.orm_model`, and the plugin class links the schema through `environment_configuration`:

```python
class PostgreSQLEnvironmentConfiguration(BaseTechnicalAssetEnvironmentConfiguration):
    __tablename__ = "postgresql_environment_configurations"

    engine_version: Mapped[str] = mapped_column(String, nullable=False)
    size: Mapped[str] = mapped_column(String, nullable=False)
    storage_gb: Mapped[int] = mapped_column(Integer, nullable=False)
    instance_name: Mapped[str] = mapped_column(String, nullable=False)


class PostgreSQLEnvironmentConfigurationSchema(EnvironmentSettings):
    engine_version: EngineVersion = env_field(...)
    size: Size = env_field(...)
    storage_gb: StorageGb = env_field(...)
    instance_name: str = env_field(...)

    class Meta:
        orm_model = PostgreSQLEnvironmentConfigurationModel


class PostgreSQLTechnicalAssetConfiguration(TechnicalAssetPlugin):
    environment_configuration: ClassVar[type[EnvironmentSettings]] = PostgreSQLEnvironmentConfigurationSchema
```

Create the table in a migration like any other plugin table, see [Migrations](#migrations). The portal owns the rows: it creates them, deletes them when an environment is removed from the Data Product, and reads and writes them through the API.

#### Options and defaults

Each setting is one field on the schema, declared with `env_field`. What you declare decides what the user sees in the Environment Settings table:

| The user should... | Field type        | `type=`                                                    | Also give                                       |
|--------------------|-------------------|------------------------------------------------------------|-------------------------------------------------|
| pick from a list   | an `Enum`         | `UIElementType.Select` (dropdown) or `UIElementType.Radio` | `options`: one `SelectOption` per `Enum` member |
| tick a box         | `bool`            | `UIElementType.Checkbox`                                   |                                                 |
| type a value       | `str`, `int`, ... | `UIElementType.String`                                     |                                                 |

The `label` of a `SelectOption` is what the user reads, and its `value` is what gets stored. Pass `tooltip=` to show a help icon next to the setting's name. Every per-environment field needs a value in every Environment: `Optional[...]` isn't supported yet. If a field doesn't match a row of this table, for example a dropdown without options, the portal won't start and the error names the field.

Store a list setting in a `String` or `Integer` column, not a database enum. Adding an option then only means adding it to the `Enum` and to `options`.

Next, say what each Environment starts with and what it can't pick:

- `default`: the starting value in every Environment.
- `default_per_environment`: a different starting value for the Environments you list.
- `disabled_per_environment`: options the user sees but can't pick in the Environments you list. Hovering one tells the user to contact their administrator if they expected it.

Environments are listed by acronym, such as `dev` or `prd`. An Environment you don't list gets `default`, with nothing disabled.

```python
class Size(str, Enum):
    small = "small"
    medium = "medium"
    large = "large"


class PostgreSQLEnvironmentConfigurationSchema(EnvironmentSettings):
    size: Size = env_field(
        label="Size",
        type=UIElementType.Select,
        options=[
            SelectOption(label="Small", value=Size.small),
            SelectOption(label="Medium", value=Size.medium),
            SelectOption(label="Large", value=Size.large),
        ],
        default=Size.small,
        default_per_environment={
            "prd": Size.medium,
        },
        disabled_per_environment={
            "dev": {Size.large},
        },
    )
    instance_name: str = env_field(
        label="Instance name",
        type=UIElementType.String,
        default="{database:.16}-{schema:.36}-{environment}",
        default_per_environment={
            "prd": "{database:.16}-{schema:.36}",
        },
    )
```

A string default can contain `{environment}`, the environment acronym, and `{field}` placeholders that refer to the plugin's shared fields, such as `{database}`. Add `:.N` to keep only the first N characters, such as `{schema:.36}`, so a default stays within a length limit. The form fills them in live until the user edits the cell, and the portal renders them the same way on the server when the values are left out.

Defaults are copied into each cell once: when the technical asset is created, and when an environment is added to the Data Product. Changing a default later doesn't touch existing technical assets. Defaults must be valid: if one doesn't parse, uses a disabled option or can't be rendered, the request fails with a 400.

#### Validation

The portal rejects unknown environments and fields, values that don't fit the schema, and options that are disabled. It only checks disabled options on cells that changed in the current save, so disabling an option doesn't break technical assets that already use it. To retire an option, disable it everywhere rather than removing it from the `Enum`. Removing it makes stored values invalid, so only do that together with a migration that rewrites them. A missing environment in the submitted values is an error.

For your own checks, override `validate_environment_configuration`. It receives the values of all environments at once, keyed by environment id, so it can check across environments, and it gets a database session for lookups. Raise `EnvironmentConfigurationError` with one `EnvironmentFieldError` per problem. The form shows each one on its cell. The PostgreSQL plugin uses it to check the `instance_name` of every environment: its format, that no other environment of the same technical asset uses it, and that no other PostgreSQL technical asset uses it. `context.technical_asset.id` is empty on create and holds the technical asset on update, which is how the lookup skips the rows of the technical asset being saved:

```python
def validate_environment_configuration(self, values, context, db):
    errors = [
        EnvironmentFieldError(
            environment_id=environment_id,
            field="instance_name",
            message="Instance name is already used by another Technical Asset",
        )
        for environment_id, cell in values.items()
        if instance_name_exists(db, cell["instance_name"], context.technical_asset.id)
    ]
    if errors:
        raise EnvironmentConfigurationError(errors)
```

It runs on create and on every save, whatever the technical mapping. The form also runs it right after each change, through a check that saves nothing, so it must not write anything. A rule on a single cell can also be a pydantic `field_validator` on the settings class, and its message shows on the cell. Those validators also run when stored values are read, though, so making such a rule stricter later breaks loading existing technical assets. Put rules you might tighten, like the `instance_name` format, in `validate_environment_configuration`. `validate_configuration` stays as it is for the shared fields. Slow checks, such as a database lookup, belong here. A save starts a provisioning run that can't be cancelled safely, so catch problems before it.

#### Adding the fields to an existing plugin

When you add per-environment fields to a plugin that already has technical assets, your migration has to write the values that are actually deployed for every existing technical asset in every environment of its Data Product. The portal never fills in defaults for existing technical assets, because a wrong default would change running infrastructure. If a row is missing, reading the technical asset fails with an error instead of falling back to a default.

The [PostgreSQL migration](https://github.com/conveyordata/data-product-portal/blob/main/plugins/portal_plugins/postgresql/versions/postgresql_0002_environment.py) creates the table and then backfills it with one `INSERT ... SELECT` over the existing configurations and the environments of their Data Products. It uses the plugin's defaults because that is what was deployed before. Replace them with your real values if your assets differ.

### Settings

If your plugin needs settings, such as the URL of the tool a link points to, read them from environment variables in your own package. The portal's settings only hold what the portal itself needs. [Pydantic settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) is already installed with the portal:

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    MY_TOOL_BASE_URL: str = ""


settings = Settings()
```

Set the variables on the portal's container next to `ENABLED_PLUGINS` (see step 4).

### MCP tools

If your portal runs the MCP server, a plugin can add its own tools to it by overriding `register_mcp_tools`, and add to the server's instructions with the `mcp_instructions` attribute. The Glue plugin does both, see its [`mcp_tools.py`](https://github.com/conveyordata/data-product-portal/blob/main/plugins/portal_plugins/glue/mcp_tools.py).

## Step 3: Tell the portal about your plugin

The portal finds plugins through a standard Python feature called [entry points](https://packaging.python.org/en/latest/specifications/entry-points/). In your package settings, you list your plugin classes under the group `data_product_portal.plugins`. When the package is installed, the portal sees that list and loads your plugins.

Each entry has a name of your choice on the left, and the location of the class on the right, written as `module:Class`. The portal's own [`plugins/pyproject.toml`](https://github.com/conveyordata/data-product-portal/blob/main/plugins/pyproject.toml) is a working example.

<Tabs groupId="package-manager">
<TabItem value="poetry" label="Poetry">

With Poetry 2 or later, add this to `pyproject.toml`:

```toml
[project.entry-points."data_product_portal.plugins"]
github = "my_portal_plugins.github.schema:GitHubPlugin"
glue = "my_portal_plugins.glue.schema:GlueTechnicalAssetConfiguration"
```

Poetry versions before 2.0 use a slightly different table:

```toml
[tool.poetry.plugins."data_product_portal.plugins"]
github = "my_portal_plugins.github.schema:GitHubPlugin"
glue = "my_portal_plugins.glue.schema:GlueTechnicalAssetConfiguration"
```

</TabItem>
<TabItem value="uv" label="uv">

Add this to `pyproject.toml`:

```toml
[project.entry-points."data_product_portal.plugins"]
github = "my_portal_plugins.github.schema:GitHubPlugin"
glue = "my_portal_plugins.glue.schema:GlueTechnicalAssetConfiguration"
```

</TabItem>
<TabItem value="setuptools" label="setuptools">

Add it to the `setup()` call in `setup.py`:

```python
entry_points={
    "data_product_portal.plugins": [
        "github = my_portal_plugins.github.schema:GitHubPlugin",
        "glue = my_portal_plugins.glue.schema:GlueTechnicalAssetConfiguration",
    ],
},
package_data={"": ["*.svg", "versions/*.py"]},
```

</TabItem>
</Tabs>

Your icons and the `versions/` folder have to be part of the package you build, or the portal can't find them. Setuptools leaves them out unless you list them in `package_data`, as above. Whichever tool you use, build the package and check its contents with `unzip -l dist/*.whl`.

## Step 4: Add the plugin to your portal

The portal runs as a Docker image, and your plugin has to be installed in that image. You don't need to rebuild the portal for this. Start from the official image and install your package on top of it:

```dockerfile
FROM public.ecr.aws/conveyordata/data-product-portal:0.8.0

RUN pip install my-portal-plugins==0.1.0
```

If your package isn't published to a package index, `COPY` the built wheel into the image and `pip install` that file instead.

Build the image and push it to your own registry. If you deploy with the Helm chart, point it at your image with `image.repository` and `image.tag`. The chart runs the database migrations from the same image before the portal starts, so your plugin's table is created on the first deploy.

If you are using k8s to deploy your image turn the plugin on by adding its `name` to the list of enabled plugins. With Helm, that is `enabled_plugins` in your values file:

```yaml
enabled_plugins:
  - GitHubPlugin
  - GlueTechnicalAssetConfiguration
```

If not, set the `ENABLED_PLUGINS` environment variable to a JSON list, such as `'["GitHubPlugin", "GlueTechnicalAssetConfiguration"]'`. This will enable all the plugins you list.

A plugin that is installed but not enabled still gets its migrations, and technical assets that already exist keep working. It just won't show up for new ones.

## Check that it works

When the portal starts, it logs every plugin it found:

```
Discovered plugins: GitHubPlugin, GlueTechnicalAssetConfiguration, ...
```

If your plugin isn't in that list, the entry point from step 3 is usually the cause: check the group name and the `module:Class` path. If it is in the list but doesn't show up in the portal, check that its `name` is in the enabled plugins.
Other setup problems may appear either in startup logs or when the portal loads the plugin's metadata; use the reported error to identify the failing configuration.

## Step 5: Reuse your definition in a provisioner

Your plugin tells the portal which fields a Technical Asset Type has. A [provisioner](./provisioner.md) needs the same fields to build the real resources, for example the database a data product owner asked for. Put those fields in one file and import that file on both sides. The portal and the provisioner then always agree on them.

```mermaid
%%{init: {'theme': 'base', 'themeVariables': { 'primaryColor': '#F2F1EC', 'edgeLabelBackground':'#ffffff', 'tertiaryColor': '#ffffff', 'primaryTextColor': '#000000', 'lineColor': '#8A95A5', 'fontFamily': 'inter, helvetica, sans-serif'}}}%%
graph TB
    Config["<b>config.py</b><br/>my_portal_plugins/postgres/config.py<br/><i>the fields of the Technical Asset Type</i>"]
    Schema["<b>schema.py</b><br/>my_portal_plugins/postgres/schema.py<br/><i>the plugin: tile, form, database table</i>"]
    Provisioner["<b>Your provisioner</b><br/><i>a separate service that builds the resources</i>"]
    Portal["<b>Portal</b>"]
    Infra["<b>Your infrastructure</b>"]

    Config -->|imported by| Schema
    Config -->|imported by| Provisioner
    Schema -->|loaded at startup| Portal
    Portal -->|sends events to| Provisioner
    Provisioner -->|reads and creates Technical Assets| Portal
    Provisioner -->|builds| Infra

    classDef fileBox fill:#FFFFFF,stroke:#8A95A5,stroke-width:2px,rx:5,ry:5;
    class Config,Schema fileBox;
    classDef mainBox fill:#F2F1EC,stroke:#8A95A5,stroke-width:1px,rx:5,ry:5;
    class Portal,Provisioner,Infra mainBox;
```

### Split the plugin folder

Give each plugin folder two files. `config.py` holds the fields and `schema.py` holds the plugin:

```
my_portal_plugins/
└── postgres/
    ├── config.py   # the Technical Asset Type: its fields, nothing else
    ├── schema.py   # the plugin: builds on config.py and adds what only the portal needs
    └── ...
```

### config.py: the fields

`config.py` describes the Technical Asset Type and nothing more. It holds the fields of the configuration and of the [settings per environment](#settings-per-environment) as plain Pydantic models. The configuration extends `TechnicalAssetConfiguration` from the provisioner SDK (`data-product-portal-sdk`), which gives it `from_configuration` and `to_dict`.

Don't import anything from the portal package in this file. The provisioner imports it, and the provisioner doesn't have the portal installed.

```python
from enum import Enum
from typing import ClassVar

from pydantic import BaseModel
from sdk.plugins import TechnicalAssetConfiguration


class Size(str, Enum):
    small = "small"
    large = "large"


class PostgresConfiguration(TechnicalAssetConfiguration):
    name: ClassVar[str] = "PostgresTechnicalAssetConfiguration"

    database: str
    schema_name: str = ""


class PostgresEnvironmentSettings(BaseModel):
    size: Size
    instance_name: str
```

### schema.py: the plugin

The plugin class extends your configuration from `config.py` and `TechnicalAssetPlugin`. It gets its fields and its `name` from `config.py`, so you only add the portal parts from [Step 2](#step-2-write-your-plugin): the tile, the form and the database table.

```python
class PostgresEnvironmentSettingsSchema(PostgresEnvironmentSettings, EnvironmentSettings):
    size: Size = env_field(label="Size", type=UIElementType.Select, ...)
    instance_name: str = env_field(label="Instance name", type=UIElementType.String, ...)

    class Meta:
        orm_model = PostgresEnvironmentConfigurationModel


class PostgresPlugin(PostgresConfiguration, TechnicalAssetPlugin):
    environment_configuration: ClassVar[type[EnvironmentSettings]] = PostgresEnvironmentSettingsSchema

    _platform_metadata = PlatformMetadata(display_name="Postgres", ...)

    class Meta:
        orm_model = PostgresModel
```

The settings per environment need one extra line per field. Pydantic only accepts `env_field` on a field that also states its type, so you write each settings field once more in `schema.py`. The types still come from `config.py`. If you add a field to `config.py` and forget it in `schema.py`, the portal fails to load the plugin with the error `<field> must be declared with env_field`.

### The provisioner

Your provisioner imports `config.py` and never `schema.py`. When it reads a Technical Asset:

- `from_configuration` turns the asset's configuration into your model. It returns `None` when the asset has a different Technical Asset Type, so you can skip that asset.
- `environment_values` holds the settings per environment, keyed by environment id. Validate each entry with your settings model.

```python
from sdk.api_client.api.data_products_technical_assets import get_technical_asset

from my_portal_plugins.postgres.config import PostgresConfiguration, PostgresEnvironmentSettings

asset = await get_technical_asset.asyncio(data_product_id=data_product_id, id=asset_id, client=client)
configuration = PostgresConfiguration.from_configuration(asset.configuration)
if configuration is not None:
    for environment_id, values in asset.environment_values.additional_properties.items():
        settings = PostgresEnvironmentSettings.model_validate(values.to_dict())
        ...  # provision settings.instance_name of settings.size for configuration.database
```

To create a Technical Asset, pass an instance of your configuration model as its `configuration`. The [basic demo's provisioner](https://github.com/conveyordata/data-product-portal/blob/main/demo/basic/provisioner/provisioner/reconciler.py) reads and creates Technical Assets this way, using the PostgreSQL type that ships with the portal.

### Packaging

The provisioner needs `config.py` but not the portal. Make `data-product-portal` an optional dependency of your plugin package, and depend on `data-product-portal-sdk` directly:

```toml
[project]
dependencies = ["data-product-portal-sdk==0.8.0"]

[project.optional-dependencies]
portal = ["data-product-portal==0.8.0"]
```

Install `my-portal-plugins` in the provisioner, and `my-portal-plugins[portal]` while you develop the plugin. The portal image already contains the portal package, so [Step 4](#step-4-add-the-plugin-to-your-portal) stays the same.

The Technical Asset Types that ship with the portal are examples. `sdk.plugins` has a copy of each of their configurations, such as `sdk.plugins.PostgreSQLTechnicalAssetConfiguration`, so a provisioner can use them without installing the plugins.
