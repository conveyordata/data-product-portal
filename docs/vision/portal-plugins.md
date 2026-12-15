# Portal Plugin Vision

> This document describes where we want Portal plugins to go. Not all of it is supported today.

Portal plugins connect Portal's data products to the technical assets in a customer's infrastructure.Customers go through three phases, and plugins must support them in each one. Brownfield customers typically move through them in order; greenfield customers can start at phase 3. Plugins should work out of the box, so customers can roll them out without writing custom plugins for everything.

## 1. Register the brownfield

Customers start using Portal with the infrastructure they already have, without migrating first. Plugins map existing assets to data products, for example: "these S3 buckets, with this folder in them, are part of this data product." Once registered, customers can log who has access to what and start doing governance.

Access requests already work, but they only alert the infra team, who grant the access manually for now.

Later we can look into automating this brownfield registration.

## 2. Automate access

Access is requested and approved in Portal. In phase 1 the infra team grants access manually. In this phase, plugins automate that flow: once a request is approved in Portal, access is granted in the infrastructure right away.

## 3. Standardize the platform

We should help our customers with choosing and rolling out a standard strategy for their technical assets. Portal provides a default configuration, shows how the platform behaves, and plugins provision assets according to the chosen strategy.

For S3, for example, a strategy decides how buckets are divided:
- one shared bucket per environment (for example, one development bucket for everyone) with a path per data product
- one bucket per domain with a path per data product
- one bucket per data product

Portal should support these, but a customer will most likely only choose one
