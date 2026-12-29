<!-- PROJECT SHIELDS -->
[![Contributors][contributors-shield]][contributors-url]
[![Forks][forks-shield]][forks-url]
[![Stargazers][stars-shield]][stars-url]
[![Issues][issues-shield]][issues-url]
[![APACHE License][license-shield]][license-url]
[![OpenSSF Scorecard][scorecard-shield]][scorecard-url]
[![Nightly Docker Compose][nightly-docker-shield]][nightly-docker-url]

# Data Product Portal

[![Product screenshot][product-screenshot]](https://raw.githubusercontent.com/conveyordata/data-product-portal/main/images/homepage.png)

## Introduction

The Data Product Portal enables to **_scale_** building data products across all departments in an organisation in a
**_self-service_** manner. It does so by providing a guided setup for creating data products, with proper approval processes
that will **_enable governance by design_** for data initiatives. The portal is a process tool that helps data professionals
do their work more efficiently while providing governance and insights into how data is being used throughout the organisation.

Unlike traditional data catalogs that primarily focus on describing data, the Data Product Portal guides you through
the entire data product development lifecycle. This includes self-service and secure access to tools, data platforms,
data sources, and sharing concepts, ensuring control and oversight for business stakeholders.

Our goal is to bridge the gap between data governance, data platforms and data catalogs and provide a 360 view of all
ongoing data initiatives that is easy to understand by everybody.

To read more about it, please check out our [announcement blogpost](https://www.dataminded.com/resources/introducing-data-product-portal-an-open-source-tool-for-scaling-your-data-products?utm_source=github-portal-readme&utm_medium=referral).

## Who is it for?

The Data Product Portal is designed for data teams within businesses that aim to build their own use cases in a
self-service way, embracing data product thinking. It automates many of the onboarding steps required to start building
data platforms.

While the portal is technology-agnostic and can integrate with various clouds, tools, and datasets, it requires initial
support from your data platform team for installation and integration. We offer several standard integrations at launch
and plan to extend these over time.

If your organization has only one data team or a limited number of use cases, the data product portal might not be
something for you. With the data product portal we aim to help organisations that want to scale building data products
by offering self-service capabilities.

## Concepts

The Data Product Portal guides product teams through the data product life cycle, considering all governance aspects
required by modern organizations. The full details of the concepts can be found in the [portal documentation](https://docs.dataproductportal.com/docs/category/concepts),
but here is a brief overview of the main concepts:

### Data Products

A data product is a scoped data initiative with a clear goal, led by a data product owner. The owner manages the team,
requests access to output ports, and follows a governed, standardized, and compliant process tailored to the organization’s
needs. All access, tooling, and interactions are configured at the data product level, ensuring safe and isolated
development.

### Users

Users are individuals who work on a data product in specific roles, gaining access to tools and data sources based on
their roles. They perform various actions such as interacting with data, releasing pipelines, and merging pull requests.
Users can work on multiple data products but must choose which one they are working on at any given time, ensuring data
is used in the right context.

### Output Ports

Output ports group one or more technical assets and are the level at which read data access is granted to a data product.
Output ports owners, typically business-related individuals, approve access to specific data products. Access is granted to
data products rather than users, guaranteeing that data is used only for the approved scope.

### Technical Assets

Technical assets are the physical outputs of a data product, such as files, tables, or topics. They are associated with a data product
that has full read and write permissions. Technical assets are never directly shared unless they are part of an output port,
allowing safe development until they are ready for organizational sharing.

## Benefits

Adopting the Data Product Portal offers several benefits:
- **Guided Setup:** Step-by-step assistance involving the right stakeholders for creating data products, requesting
access, adding users and registering new data for sharing with other data products.
- **Governance by Design:** Ensures that data products are compliant with the organization’s data governance policies and
standards, with proper approval processes and access controls.
- **Scale across the organization:** Enables all departments to start new data initiatives easily without having to depend on
a central team.
- **Tech Translation:** Converts high-level concepts into specific configurations settings for platforms like AWS,
Azure, Databricks, Snowflake, and others, making sure that each data product is correctly separated and not impacting
each other.
- **User-Friendly Interface:** Makes it easy for business users and people working with data to understand and navigate
the data landscape.
- **Self-service:** Enables departments and teams to start new data initiatives easily without having to depend on a
central team. 
- **Comprehensive Overview:** Combines data catalogs, data platforms and data governance aspects into a single 360
overview of all ongoing data initiatives.

# Additional resources

## Portal Documentation

The portal documentation can be found [online](https://docs.dataproductportal.com/) or the [docs](docs/user-facing/docs/intro.md) folder.
It contains more detailed information about concepts, how-to guides, installation instructions, user guides, and more.

## General Blogposts

- [Announcement Blogpost](https://www.dataminded.com/resources/introducing-data-product-portal-an-open-source-tool-for-scaling-your-data-products?utm_source=github-portal-readme&utm_medium=referral)
- [A User Interface to your Data Platform](https://www.dataminded.com/resources/why-you-should-build-a-user-interface-to-your-data-platform?utm_source=github-portal-readme&utm_medium=referral)
- [The State of Data Products](https://www.dataminded.com/resources/the-state-of-data-products-in-2024?utm_source=github-portal-readme&utm_medium=referral)
- [How to Structure Data for Self-Service Data Teams](https://www.dataminded.com/resources/beyond-medallion-how-to-structure-data-for-self-service-data-teams?utm_source=github-portal-readme&utm_medium=referral)
- [Data Modeling for Data Products](https://www.dataminded.com/resources/data-modelling-in-a-data-product-world?utm_source=github-portal-readme&utm_medium=referral)
- [Source-Aligned Data Products](https://www.dataminded.com/resources/source-aligned-data-products-the-foundation-of-a-scalable-data-mesh?utm_source=github-portal-readme&utm_medium=referral)

## Technical Blogposts

- [Data Product Integrations: OIDC](https://www.dataminded.com/resources/data-product-portal-integrations-1-oidc?utm_source=github-portal-readme&utm_medium=referral)
- [Data Product Integrations: Helm and Kubernetes](https://www.dataminded.com/resources/data-product-portal-integrations-2-helm?utm_source=github-portal-readme&utm_medium=referral)
- [Data Product Integrations: Data platforms](https://www.dataminded.com/resources/the-data-product-portal-integrates-with-your-preferred-data-platform?utm_source=github-portal-readme&utm_medium=referral)

# Getting Started

## Local Sandbox

### Prerequisites

#### Docker

- Install [Docker](https://docs.docker.com/get-docker/) on your machine.

### Installation

- Ensure your Docker service is running.

- In order to set up a local 'production-like' server with a connection to a database, run the command below in the root of this project.
  ```sh
  docker compose up
  ```

- If you want to make sure recent changes in the repository are reflected, run the command below instead.
  ```sh
  docker compose up --build
  ```
- Now visit http://localhost:5050 to check it out!

### Sample Data

While running in sandbox mode, the Portal will be automatically seeded with sample data (incl. users, data products,
output ports, ...). The source of this data can be found in the [sample_data.sql](./backend/sample_data.sql) file.
If you want to see different data in the sandbox mode, you can either modify this file or create your custom data file
and reference that one in the [compose.yaml](compose.yaml) instead of the 'sample_data.sql' file.

### Limitations

The default local sandbox is [configured](.env.docker) to *disable OAuth*. This allows for a
very easy first-time setup that will give you a quick overview of the functionality the Data Product Portal provides. If
you want to explore additional technical integrations, more setup is required (see below).

## Local Development

### Prerequisites

#### Pre-commit hooks

It is recommended that you enable the pre-commit hooks the moment you start contributing to the project.

- Install pre-commit ([pip](https://pre-commit.com) / [brew](https://formulae.brew.sh/formula/pre-commit)) on your machine.
- Run the command below in the root of this project.
  ```sh
  pre-commit install
  ```

### Backend

For backend specific instructions, check [backend/README.md](backend/README.md)

### Frontend

For frontend specific instructions, check [frontend/README.md](frontend/README.md)

# Integrations

The data product portal comes with default integrations for many different platform technologies. Check out the
[integrations](integrations/README.md) folder for more information. These integrations are meant as an example on how
you can translate the data product portal configuration to a practical implementation for your data platform.

![Integrating portal with your data platform](images/img.png)

Right now we support the following integrations (see the [plugins](plugins/) folder):
- **AWS**: S3, Glue, Athena, Redshift, Parameter Store
- **Azure**: Blob Storage
- **Databricks**, **Snowflake** and **PostgreSQL**
- **Conveyor**: A data product workflow manager that helps you build data products in a self-service manner

A more detailed explanation of how to integrate the data product portal with your data platform can be found in our
[platform integration blogpost](https://www.dataminded.com/resources/the-data-product-portal-integrates-with-your-preferred-data-platform?utm_source=github-portal-readme&utm_medium=referral).

More integrations are to come. If you have a specific
request for a technology integration, please don't hesitate to reach out to us. Even better would be to create a pull
request with the integration you would like to see in the data product portal.

# Production Installation

Please find the relevant info in [Getting Started](docs/user-facing/docs/getting-started/installation.md).

# Release Process

Write the release notes under `## Unreleased` in the [Changelog](docs/user-facing/docs/release-notes.md) as changes land on main, in one of these sections:

- `### Significant changes`: breaking changes, changes that need action when upgrading, and headline features. Give each a `####` title and one short paragraph on what changes and what to do, with bullets for details if needed.
- `### Features` and `### Bug fixes`: one line each, starting with the area it affects, such as `**[UI]**:` or `**[API/SDK]**:`, and without a period at the end.

Leave out the PR link: `task release` adds it from the commit that last changed the line. Add the links yourself only when several PRs belong to one entry, or when you reword an entry of another PR.

To release:

- On an up-to-date main, run `task release -- patch` (or `minor`, `major`). It works out the next version from the last tag, adds the PR links, shows the release notes and asks you to confirm.
- It opens one `release/x.y.z` PR that sets the version everywhere, moves the unreleased release notes under the new version and refreshes the docs snapshot (a new one for a minor or major release).
- Merge the PR once CI is green, then push the tag with the command `task release` printed. It tags the release PR's merge commit and refuses to tag anything while the PR is not merged. The tag starts the release workflow, which runs the end-to-end tests and then publishes.
- If main moves while the release PR is open, update the branch, move any new notes from `## Unreleased` under the new version, add their PR links and copy the docs again (`rsync -a --delete docs/user-facing/docs/ docs/user-facing/versioned_docs/version-x.y.x/`).
- If the release workflow fails before publishing (in the end-to-end tests), delete the tag (`git push origin --delete vx.y.z && git tag -d vx.y.z`), fix main and tag again. Once something is published, the version is taken: release the fix as a new patch.

# Contributing

Contributions are what make the open source community such an amazing place to learn, inspire, and create. Any
contributions you make are **greatly appreciated**.

Check our [Contributing Guidelines](CONTRIBUTING.md).

# License

Distributed under the APACHE 2.0 License Copyright 2024 Dataminded. See [LICENSE](LICENSE.md) for more information.

# Data Tracking Transparency

This project has the possibility to track the actions of users using Data Product Portal in order to improve the UI and design.
It also helps with error tracking and efficient debugging.
The tracking is off by default and kept to a minimum. Check [frontend/README.md](frontend/README.md) for more details.

# Contact

**Email**: [info@dataminded.com](mailto:info@dataminded.com) \
**Slack**: [link to join](https://join.slack.com/t/dataproductportal/shared_invite/zt-2r47r0icj-PAYbbklmH6gPz9A6bJ144Q)

Project Link: [https://github.com/conveyordata/data-product-portal](https://github.com/conveyordata/data-product-portal)

<!-- MARKDOWN LINKS & IMAGES -->
<!-- https://www.markdownguide.org/basic-syntax/#reference-style-links -->

[contributors-shield]: https://img.shields.io/github/contributors/conveyordata/data-product-portal.svg?style=for-the-badge

[contributors-url]: https://github.com/conveyordata/data-product-portal/graphs/contributors

[forks-shield]: https://img.shields.io/github/forks/conveyordata/data-product-portal.svg?style=for-the-badge

[forks-url]: https://github.com/conveyordata/data-product-portal/network/members

[scorecard-shield]: https://img.shields.io/ossf-scorecard/github.com/conveyordata/data-product-portal.svg?style=for-the-badge

[scorecard-url]: https://img.shields.io/ossf-scorecard/github.com/conveyordata/data-product-portal

[stars-shield]: https://img.shields.io/github/stars/conveyordata/data-product-portal.svg?style=for-the-badge

[stars-url]: https://github.com/conveyordata/data-product-portal/stargazers

[issues-shield]: https://img.shields.io/github/issues/conveyordata/data-product-portal.svg?style=for-the-badge

[issues-url]: https://github.com/conveyordata/data-product-portal/issues

[license-shield]: https://img.shields.io/github/license/conveyordata/data-product-portal.svg?label=license&style=for-the-badge

[license-url]: https://github.com/conveyordata/data-product-portal/blob/master/LICENSE.md

[product-screenshot]: images/homepage.png

[nightly-docker-shield]: https://img.shields.io/github/actions/workflow/status/conveyordata/data-product-portal/nightly-build.yml?label=Nightly%20Docker%20Compose&style=for-the-badge

[nightly-docker-url]: https://github.com/conveyordata/data-product-portal/actions/workflows/nightly-build.yml
