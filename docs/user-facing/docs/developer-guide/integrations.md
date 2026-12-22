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

- By default, the dataset is named `<Data Product namespace>__<Technical Asset namespace>`. Characters BigQuery doesn't allow, such as hyphens, become underscores. Underscores at the start are dropped, because BigQuery hides those datasets.
- Different namespaces can lead to the same name: `raw-v1` and `raw_v1` both become `raw_v1`. The portal refuses a generated name that another Technical Asset already has, and, with either technical mapping, a filled-in dataset that a Technical Asset of another Data Product already has. It can't know about datasets that were never registered in the portal. Technical Assets of one Data Product can share a dataset by filling it in.
- An owner can fill in another dataset. With the default technical mapping, it must start with the Data Product's namespace, written with the same underscores, and a double underscore.
- With the custom technical mapping, the owner has to fill in the dataset.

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
