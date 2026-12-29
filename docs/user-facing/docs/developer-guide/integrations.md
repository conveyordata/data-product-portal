---
id: integrations
title: Data Platform Integrations
sidebar_label: Integrations
sidebar_position: 4
---

# Integrate portal in your landscape

The Data Product Portal helps you organize the process of building data products at scale in a self-service manner.

Most organizations leverage cloud data platform technologies like **AWS**, **Azure**, **Databricks**, **Snowflake**, etc.
This portal integrates with those platforms to streamline development workflows and governance.

![A high-level representation of how to integrate the Data Product Portal](./img/img.png)

---

## Overview

This section describes how to integrate the portal with your platform of choice. The [`integrations`](https://github.com/conveyordata/data-product-portal/tree/main/integrations) folder provides **sample implementations** that translate portal configurations into:

- Data access configuration
- Platform tooling setup
- User permission mapping
- Data product lifecycle automation

### Currently Supported Integrations

- **AWS**: S3, Glue, Athena, Redshift, Parameter Store
- **Conveyor**: A [self-service workflow manager](https://conveyor.dataminded.com/) for Data Products
- **Agno**: [An agent platform](https://www.agno.com/)
- **Azure**: Blob Storage
- **Google Cloud**: BigQuery. You can register datasets, see [BigQuery setup](#bigquery-setup)
- **Databricks**: We support registering elements from the catalog
- **PostgreSQL**: The [open source object-relational database system](https://www.postgresql.org/). You can register schemas, databases, tables etc.
- **OSI**: [Open Semantic Interchange](https://open-semantic-interchange.org/) which registers your semantic layers
- **Snowflake**: You can register schemas, databases, tables etc

You can build an integration yourself without changing the portal. You define and install plugins as a Python package to add integrations to your portal image. See [Adding Integrations](./adding-integrations.md) for how to build one.

## Automatically provisioning infra when Portal changes

To update your infrastructure automatically when portal changes we support provisioning via our SDK, you can find more
details in the[`How to use the provisioner SDK`](./provisioner.md)


## AWS Mapping

Here's how the core concepts of the Data Product Portal map to AWS resources:

| Portal Concept        | AWS Resource(s)                                                        |
|-----------------------|------------------------------------------------------------------------|
| **Data Environments** | S3 buckets, Glue databases/tables                                      |
| **Data Products**     | IAM roles/policies granting scoped access to S3 and Glue               |
| **Output Ports**      | Groups of S3 paths and Glue tables                                     |
| **Technical Assets**  | Shareable outputs: S3 paths, Glue tables, Athena queries               |
| **Users**             | Access is managed via IAM roles and policies provisioned by the portal |


## BigQuery setup

Enable `BigQueryTechnicalAssetConfiguration` in `ENABLED_PLUGINS`. A Technical Asset of this type is one BigQuery dataset.

The owner chooses what the dataset is named after:

| Choice                           | Dataset, for Data Product `sales` and Technical Asset `orders` in `prd`  |
|----------------------------------|--------------------------------------------------------------------------|
| Data Product and Technical Asset | `sales__prd__orders`                                                     |
| Data Product only                | For example `sales_prd`. Only offered when you configure a format for it |
| Own name                         | What the owner fills in, for example `old_sales_{environment}`           |

Set the formats with environment variables on the portal's container, before the first Technical Asset is created:

| Variable                               | Default                                  | Placeholders                                        |
|----------------------------------------|------------------------------------------|-----------------------------------------------------|
| `BIGQUERY_DATASET_FORMAT`              | `{data_product}__{environment}__{asset}` | `{data_product}` and `{asset}`, and `{environment}` |
| `BIGQUERY_DATA_PRODUCT_DATASET_FORMAT` | Empty: the choice isn't offered          | `{data_product}`, and `{environment}`               |

- `{data_product}` and `{asset}` are namespaces and `{environment}` is the acronym of the environment, in lowercase. Characters BigQuery doesn't allow, such as hyphens, become underscores, and underscores at the start and end are dropped.
- `{environment}` is optional. Leave it out only when every environment has its own Google Cloud project; otherwise the environments share one dataset.
- The name is stored when the Technical Asset is created, with `{environment}` still open. Changing a format later doesn't rename existing datasets, and an environment that is added later gets its name automatically. `dataset_id` in the configuration holds the stored name; a provisioner replaces `{environment}` in it.
- The portal refuses a generated name that another Technical Asset already has, and an own name that a Technical Asset of another Data Product already has. Technical Assets of one Data Product can share a dataset with an own name. The portal can't know about datasets that were never registered in it.

To show the full `project.dataset` name per environment and let the GCP tile open the right project, tell the portal which Google Cloud project each environment uses, and where its datasets live:

```sql
INSERT INTO env_platform_configs (id, environment_id, platform_id, config)
SELECT gen_random_uuid(), e.id, p.id, '{"project_id": "my-project-dev"}'
FROM environments AS e, platforms AS p
WHERE e.acronym = 'dev' AND lower(p.name) = 'gcp';

INSERT INTO env_platform_service_configs (id, environment_id, platform_id, service_id, config)
SELECT gen_random_uuid(), e.id, ps.platform_id, ps.id, '[{"identifier": "default", "location": "EU"}]'
FROM environments AS e, platform_services AS ps
WHERE e.acronym = 'dev' AND ps.name = 'bigquery';
```

The project belongs to the platform, so every Google Cloud plugin shares it. Until an environment has the second row, the portal shows no BigQuery name for it. The portal only stores `location`, so a provisioner can read where to create the datasets; use `[]` as the config if you don't need it. The portal doesn't create datasets or grant access itself: a [provisioner](./provisioner.md) does.

## Conveyor Mapping

| Portal Concept        | Conveyor Resource                                           |
|-----------------------|-------------------------------------------------------------|
| **Data Environments** | Conveyor environments (execution isolation)                 |
| **Data Products**     | Conveyor projects (build, deploy, run workflows)            |
| **Users**             | Portal-managed access to Conveyor projects and output ports |

The portal manages the mapping of users to Conveyor roles through its UI and API.
