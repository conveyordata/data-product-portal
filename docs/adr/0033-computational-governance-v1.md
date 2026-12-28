# Computational Governance

**Status:** Proposed

## Context and Problem Statement

The Portal should offer useful computational governance out of the box: help producing teams see what to improve and help consumers understand how well a Data Product is documented, exposed, maintained and reused. Teams should not first have to choose a framework, configure a policy or integrate another service to get an assessment.

This first version covers documentation, interoperability, reliability and reuse, with an explainable score and history. It assesses information the Portal already manages. It does not certify the underlying data or implement a general governance framework.

The decision is to ship a concrete set of Portal-owned checks, not an empty engine into which customers must put their own rules. Additional metrics are an expected extension; new evidence may require a database migration. This does not require customer configuration or a general check framework.

Schema information can already be ingested from a [Bitol Open Data Contract Standard (ODCS) document](../docs/developer-guide/schema-information.md). V1 also uses quality summaries already submitted through the [existing quality-reporting API](../docs/developer-guide/data-quality-information.md). It does not require a new integration, execute quality tests or evaluate contract-defined rules. Products without submitted quality reports still receive the other checks.

## Decision Drivers

* Deliver a useful assessment without extra configuration or new integrations.
* Make the initial checks and their limitations explicit.
* Show concrete improvements, not an unexplained grade.
* Keep results reasonably current without excessive implementation complexity.
* Keep the score and history understandable.
* Leave room for evidence-backed additions without building a configurable framework.

## Considered Options

### Assessment policy

1. **Configurable governance engine:** let deployments supply checks, thresholds, weights and frameworks.
2. **Built-in Portal assessment:** ship one opinionated check set and scoring policy using Portal information.
3. **External governance integration first:** depend on external frameworks or measurement systems for the initial scorecard.

### Evaluation frequency

1. **Scheduled only:** evaluate daily.
2. **Scheduled and API-triggered:** also let an authorized caller request a refresh.
3. **Input-driven with daily reconciliation:** automatically refresh affected products after Portal changes, and reconcile time-based changes daily.

### Evaluation storage

1. **JSON snapshots:** store the evaluation and all its check results together in JSON.
2. **Structured results with JSON evidence:** use columns for evaluations and check results, with a check-specific JSON evidence payload.
3. **Structured results and evidence:** store counts, quality statuses, upstream observations and resource references in relational columns and tables.

## Decision Outcome

**Chosen options:** *Built-in Portal assessment*, *scheduled daily evaluation* and *structured results and evidence*.

Ship a Scorecard tab on every Data Product page with the checks below, a weighted score and history. The Portal team owns the checks, thresholds and weights in code. All checks have weight 1 in v1. There is no administrator setup, check plugin system or custom policy.

### Checks

A check evaluates one requirement. Its earned fraction ranges from 0 to 1; evidence records the facts that explain it, such as a count, status and affected Output Ports. Areas group checks for display and have no separate weight.

Each check has a stable key and an implementation in Portal code, without an individual version. Pass, partial and fail derive from the fraction rather than being stored separately. Adding a check requires a Portal deployment, not a new scoring implementation or a separate policy-activation step.

Only active Output Ports are included. An active consumer or upstream relationship has a currently valid, non-revoked approved grant; pending requests alone do not count. Consumption counts distinct other Data Products, not Explorations or individual users.

| Area             | Check                 | Full pass and partial credit                                                                                                 |
|------------------|-----------------------|------------------------------------------------------------------------------------------------------------------------------|
| Documentation    | Description           | Non-empty Data Product description; otherwise 0                                                                              |
| Documentation    | About                 | Non-empty readable About content; otherwise 0                                                                                |
| Documentation    | Usage instructions    | Non-empty readable Data Product usage instructions; otherwise 0                                                              |
| Interoperability | Published Output Port | At least one active Output Port; otherwise 0                                                                                 |
| Interoperability | Configured resources  | Share of active Output Ports with an approved link to at least one active, configured Technical Asset                        |
| Interoperability | Schema present        | Share of active Output Ports with a schema containing at least one property                                                  |
| Interoperability | Property types        | Share of schema properties with a declared logical or physical type, including nested properties                             |
| Interoperability | Property descriptions | Share of schema properties with a non-empty description, including nested properties                                         |
| Reliability      | Reported quality      | Share of active Output Ports whose latest overall quality status is `success`; an Output Port without a report does not pass |
| Reliability      | Upstream stability    | Share of distinct upstream Data Products whose latest available score is greater than 75%                                    |
| Reuse            | Active consumption    | At least one active Consuming Data Product; otherwise 0                                                                      |

Active consumption is binary: one or more distinct active Consuming Data Products passes; zero fails. There is no reuse-count target or partial credit for consumption. V1 does not introduce different scoring policies for source-aligned and consumer-aligned products, so reuse is an indicator rather than a universal measure of product value.

For products without active Output Ports, the published-Output-Port check fails; resource, schema and reported-quality checks are inapplicable. If active Output Ports exist but no properties are stored, property-type and property-description checks fail. No active upstreams makes upstream stability inapplicable. Zero consumers is a failure, not an exclusion.

Reported quality evaluates every active Output Port. Only a latest `success` earns credit; a missing report or a `warning`, `failure`, `error` or `unknown` status does not pass. If there are no active Output Ports, the check is inapplicable. It reflects the latest submitted status, not report freshness, test coverage or independently verified quality. Upstream stability measures the fraction of distinct upstream Data Products with an available score strictly greater than 75%.

### Score

The score is `100 * sum(weight * earned_fraction) / sum(weight)` across applicable checks. Missing expected information fails; it is not inapplicable.

Inapplicable checks are excluded from the score. If no applicable checks have positive weight, the score is unavailable, not zero. An unknown positively weighted check makes the score unavailable.

For example, with all 11 checks applicable, 10 passing and no Consuming Data Products, the score is `100 * 10 / 11 = 90.9%`.

### Updating results

Evaluate all Data Products once a day, processing upstream products before their consumers. Changes in the Portal appear after a later successful evaluation, generally the next daily run. V1 has no public refresh endpoint; whether input-driven invalidation is needed remains open.

| Situation                                                       | Result                                                                                    |
|-----------------------------------------------------------------|-------------------------------------------------------------------------------------------|
| An upstream has no completed evaluation or an unavailable score | Upstream stability and the dependent score are unavailable; this can propagate downstream |
| A dependency cycle exists                                       | Upstream stability fails for the products in the cycle; Input Port creation is unaffected |
| An evaluation fails                                             | Keep the last completed result as stale and show its age                                  |
| Expected information is missing                                 | Fail the relevant check; do not treat it as an evaluation error                           |
| Evidence contradicts or cannot justify a result                 | Report an evaluation error without publishing a new score                                 |

### History and evidence

Each completed evaluation is an immutable point-in-time result. Store its score, checks and supporting evidence in structured relational tables. Evidence must remain meaningful when live resources change or disappear; new evidence shapes may require migrations that preserve historical interpretation.

Each evaluation records an assessment revision. Change it when checks or their meaning change, and mark revisions in the score history. Retain the descriptions and evidence readers needed to explain old results, rather than recalculating history with today's rules. Backfilling and associations with future Data Product or Output Port versions are outside v1; see [ADR-0017](./0017-versioning.md).

### Visibility

Anyone who can see a Data Product can see its aggregate score. If they cannot access a resource needed to explain a check, redact that entire check, including its fraction, counts, contribution, references and links. Apply the same rule to history and deleted resources that can no longer be authorized.

The shared aggregate can still reveal information about restricted relationships. Preventing inference from the aggregate is outside v1; scores are not recalculated per viewer. The scorecard is advisory and does not change visibility, approvals, publishing or provisioning.

### Scope boundary and direction

The longer-term goal is opinionated, out-of-the-box computational governance based on meaningful metrics. The Portal brings evidence together and explains what it means for a Data Product; it does not become a low-level data-quality execution engine.

FAIR, DAFT/UNIVRS, new external integrations or evidence-ingestion endpoints, contract-target execution, schema drift, security scanning, support metrics, product lifecycle, tooling versions, product-type-specific scoring, custom checks and configurable weights are outside this ADR. Maturity levels are deferred for a future decision. Access-request handling speed is deferred to v2: organizational approval processes can make a universal 24-hour target misleading, and its cohort/recovery logic would increase v1 complexity. The evidence model does not introduce framework mappings or a customer extension API.

### Confirmation

Implement this check set, scorecard, daily evaluations and history. Add the introduced terms to the project glossary with the implementation. Validate the rules against representative products before release. The [implementation reference](./reference/0033-computational-governance-v1-implementation.md) describes the data model, evaluation flow and validation cases.

## Pros and Cons of the Options

### Configurable governance engine

* Good, because it can accommodate deployment-specific policies.
* Bad, because customers must design and configure governance before getting value.
* Bad, because policy versioning, plugin execution and configuration increase the first release's scope.

### Built-in Portal assessment

* Good, because existing products get an assessment without extra setup.
* Good, because a fixed policy can be explained, tested and improved by the Portal team.
* Bad, because documentation presence and configured resources are proxies, not proof of data quality.
* Bad, because grant validity and upstream scores still require scheduling and dependency handling.
* Bad, because fixed requirements will not suit every product; future evidence may justify changing them.
* Bad, because later frameworks or integrations still need new interpretation rules, refresh behavior and potentially new evidence storage.

### External governance integration first

* Good, because specialist systems can provide deeper evidence.
* Bad, because it delays value until an integration and an interpretation policy exist.
* Bad, because products without those integrations start with little useful feedback.

### Scheduled refresh versus input-driven or API-triggered refresh

* Good, because a daily run avoids tracking every relevant write and also captures time-based changes.
* Bad, because changes may not appear until the next run.
* Input-driven refresh could reduce the delay but requires reliable invalidation and dependency handling. An API trigger adds authorization and concurrency handling and relies on callers to request a refresh.

### Structured results and evidence versus JSON evidence or snapshots

* Good, because evidence is queryable through structured columns and database constraints protect stored values.
* Good, because a shared resource-reference table supports authorization without inspecting check-specific evidence.
* Bad, because new evidence shapes can require schema migrations and additional tables.
* Bad, because historical metadata and evidence readers must be retained as assessment revisions accumulate.
* JSON evidence reduces initial schema changes but shifts validation and migrations of stored evidence into application code. Relational storage does not eliminate application validation of check semantics.
