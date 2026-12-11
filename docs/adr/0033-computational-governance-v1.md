# Computational Governance

**Status:** Proposed

## Context and Problem Statement

The Portal should offer useful computational governance out of the box: help producing teams see what to improve and help consumers understand how well a Data Product is documented, exposed, maintained and reused. Teams should not first have to choose a framework, configure a policy or integrate another service to get an assessment.

This first version covers documentation, interoperability, reliability and reuse, with an explainable score and history. It assesses information the Portal already manages. It does not certify the underlying data or implement a general governance framework.

The decision is to ship a concrete set of Portal-owned checks, not an empty engine into which customers must put their own rules. Additional metrics are an expected extension: new checks and evidence shapes should not require redesigning storage. This does not require customer configuration or a general check framework.

### What we can assess today

| Information already in Portal | Useful v1 assessment | What it cannot establish |
|---|---|---|
| Data Product description, About and usage instructions | Whether documentation is present | Whether the explanation is accurate or useful |
| Output Ports, Technical Asset configurations and approved links | Whether published data has configured resources behind it | Whether a resource exists, contains data or is reachable |
| Stored Output Port schema objects and properties | Schema presence, declared types and property descriptions | Whether the schema matches the actual data |
| Submitted Output Port quality summaries | Whether every active Output Port has a latest reported quality status that is passing | Independent verification of quality tests or contract targets |
| Input Ports and their grants | Active consumption and upstream score relationships | Actual query activity (maybe through usage) or business value |
| Governance results introduced by this feature | Whether upstream products score above 75% | Independent proof of upstream data quality |

Schema information can already be ingested from a [Bitol Open Data Contract Standard (ODCS) document](../docs/developer-guide/schema-information.md). V1 also uses quality summaries already submitted through the [existing quality-reporting API](../docs/developer-guide/data-quality-information.md). It does not require a new integration, execute quality tests or evaluate contract-defined rules. Products without submitted quality reports still receive the other checks.

## Key trade-offs

* Ship a fixed, useful policy without setup, accepting that its checks and criteria will not suit every product.
* Measure Portal documentation, relationships and reported quality statuses, not independently verified data quality or availability.
* Keep a weighted score and history understandable, accepting that the score summarizes unlike checks and upstream checks require dependency handling.
* Store evaluations and check results relationally, with typed JSON evidence for each check; accept application-level evidence validation and less convenient SQL reporting in return for adding evidence shapes without schema migrations.
* Preserve the rules used by each evaluation; rule changes can alter the trend without any change to the Data Product.
* Extend through reviewed Portal changes, keeping evidence storage independent of the initial check set without building a configurable framework.

## Decision Drivers

* Deliver a useful assessment without extra configuration or new integrations.
* Make the initial checks and their limitations explicit.
* Show concrete improvements, not an unexplained grade.
* Refresh results when their inputs change.
* Keep the score and history understandable.
* Leave room for evidence-backed additions without building a configurable framework.

## Considered Options

### Assessment policy

1. **Configurable governance engine:** let deployments supply checks, thresholds, weights and frameworks.
2. **Built-in Portal assessment:** ship one opinionated check set and scoring policy using Portal information.
3. **External governance integration first:** depend on external frameworks or measurement systems for the initial scorecard.

### Evaluation frequency

1. **Scheduled only:** evaluate daily or hourly.
2. **Scheduled and API-triggered:** also let an authorized caller request a refresh.
3. **Input-driven with daily reconciliation:** automatically refresh affected products after Portal changes, and reconcile time-based changes daily.

### Evaluation storage

1. **JSON snapshots:** store the evaluation and all its check results together in JSON.
2. **Structured results with JSON evidence:** use columns for evaluations and check results, with a check-specific JSON evidence payload.
3. **Structured results and evidence:** also store counts, quality statuses and resource references relationally.

## Decision Outcome

**Chosen options:** *Built-in Portal assessment*, *input-driven with daily reconciliation* and *structured results with JSON evidence*.

Ship a Scorecard tab on every Data Product page with the checks below, a weighted score and history. The Portal team owns the checks, thresholds and weights in code. All checks have weight 1 in v1. There is no administrator setup, check plugin system or custom policy.

### Initial checks

A check evaluates one requirement. Its earned fraction ranges from 0 to 1; evidence records the facts that explain it, such as a count, status and affected Output Ports. Areas group checks for display and have no separate weight.

Each check has a stable key and an implementation in Portal code, without an individual version. Pass, partial and fail derive from the fraction rather than being stored separately. Adding a check requires a Portal deployment, not a new scoring implementation or a separate policy-activation step.

Only active Output Ports are included. An active consumer or upstream relationship has a currently valid, non-revoked approved grant; pending requests alone do not count. Consumption counts distinct other Data Products, not Explorations or individual users.

| Area | Check | Full pass and partial credit |
|---|---|---|
| Documentation | Description | Non-empty Data Product description; otherwise 0 |
| Documentation | About | Non-empty readable About content; otherwise 0 |
| Documentation | Usage instructions | Non-empty readable Data Product usage instructions; otherwise 0 |
| Interoperability | Published Output Port | At least one active Output Port; otherwise 0 |
| Interoperability | Configured resources | Fraction of active Output Ports with an approved link to at least one active, configured Technical Asset |
| Interoperability | Schema present | Fraction of active Output Ports with a schema containing at least one property |
| Interoperability | Property types | Fraction of stored properties with a declared logical or physical type, including nested properties |
| Interoperability | Property descriptions | Fraction of stored properties with a non-empty description, including nested properties |
| Reliability | Reported quality | Fraction of active Output Ports whose latest overall quality status is `success`; an Output Port without a report does not pass |
| Reliability | Upstream stability | Fraction of distinct upstream Data Products whose latest available score is greater than 75% |
| Reuse | Active consumption | At least one active Consuming Data Product; otherwise 0 |

These are the v1 checks the Portal will ship.

Active consumption is binary: one or more distinct active Consuming Data Products passes; zero fails. There is no reuse-count target or partial credit for consumption. V1 does not introduce different scoring policies for source-aligned and consumer-aligned products, so reuse is an indicator rather than a universal measure of product value.

For products without active Output Ports, the published-Output-Port check fails; resource, schema and reported-quality checks are inapplicable. If active Output Ports exist but no properties are stored, property-type and property-description checks fail. No active upstreams makes upstream stability inapplicable. Zero consumers is a failure, not an exclusion.

Reported quality evaluates every active Output Port. Only a latest `success` earns credit; a missing report or a `warning`, `failure`, `error` or `unknown` status does not pass. If there are no active Output Ports, the check is inapplicable. It reflects the latest submitted status, not report freshness, test coverage or independently verified quality.

### Score

The score is `100 * sum(weight * earned_fraction) / sum(weight)` across applicable checks. Missing expected information fails; it is not inapplicable.

Inapplicable checks are excluded from the score. If no applicable checks have positive weight, the score is unavailable, not zero. An unknown positively weighted check makes the score unavailable.

For example, with all 11 checks applicable, 10 passing and no Consuming Data Products, the score is `100 * 10 / 11 = 90.9%`.

### Updating results

Relevant Portal writes, including submitted quality-summary changes, automatically invalidate the affected products' assessments. Evaluation happens asynchronously after the write commits, using current Portal state. A daily reconciliation run also evaluates products: grant validity can change without a write. Neither a public refresh endpoint nor a new external evidence endpoint is part of v1.

One active background worker processes a queue of affected products sequentially. Upstream assessments must be processed first because their scores affect downstream results; parallel workers would need additional dependency coordination. When an upstream score or its availability changes, reevaluate affected downstream products. Output Port or relationship changes also invalidate consuming products. Dependency-graph changes conservatively invalidate all products so cycle membership is refreshed without incremental graph tracking.

A dependency cycle fails upstream stability for its members; this does not block creating Input Ports. Evaluate the graph without recursively calling score calculations.

An upstream with no completed evaluation or an unavailable score makes upstream stability unknown, so the dependent score is unavailable. This uncertainty propagates through further downstream products, even when an intermediate evaluation completed. After an upstream evaluation error, use its last completed score as stale and show its age.

Evaluation errors retain the last completed result as stale rather than publishing a failure-shaped score.

Missing expected information is a failed check, not an evaluation error. Contradictory evidence or evidence insufficient to justify a claimed fraction is an evaluation error: report it without publishing a new score.

### History, visibility and compatibility

An evaluation is a point-in-time assessment. Store evaluations and check results in separate rows with explicit columns for score, assessment revision, earned fraction, reason and input observation time. Store each check's evidence in JSONB, validated against a typed model selected by its check key and assessment revision. Counts, reported quality and upstream observations belong in those check-specific models rather than dedicated tables.

Every evidence model includes the same typed resource-reference list for authorization. Capture all resources needed to explain the result, not only failures. Authorization uses this common list, not check-specific JSON traversal. SQL constraints protect result columns; application validation checks evidence types, ranges and consistency with the earned fraction. Both are needed regardless of storage format because check semantics live in code.

Evidence records the facts used at evaluation time, not necessarily the original API payload. It must remain meaningful after live metadata or relationships change. Deleting a referenced resource must not erase the historical observation; inability to authorize that resource instead redacts the check on read. The database stores results and supporting facts, not executable checks or configurable policies.

Each completed evaluation records one `assessment_revision` for the complete built-in assessment, alongside its evidence and score. Code retains immutable assessment descriptions keyed by revision: check keys, display metadata and weights. This avoids copying the same definitions into every result while preserving their historical meaning. Increment the revision when checks are added or removed, evidence interpretation, calculation semantics, thresholds or weights change, or a behavior-changing bug is fixed. An unrelated Portal release does not change it.

Results are immutable; changes apply to future evaluations and revision changes are marked in history. Stored facts explain the old result, while the revision identifies changes in meaning that those facts alone cannot show. Retain the lightweight historical descriptions and evidence readers, not runnable old evaluators. Never interpret old results using the current assessment's definitions. There are no separately versioned checks, selectable policy versions or activation workflow.

Historical recalculation and backfilling are not in v1: current information cannot substitute for historical evidence or relationships that were not captured. Results belong to the existing Data Product identity. Their evidence is not a complete product snapshot. Association with future Data Product or Output Port versions requires a separate decision; see [ADR-0017](./0017-versioning.md).

Anyone who can see a Data Product can see its aggregate score. A check is fully redacted if the viewer cannot access any resource needed to explain it, including historical or deleted resources that can no longer be authorized. Its fraction, counts (such as Input Ports or Consuming Data Products), contribution, resource references and links are not returned, and the check cannot be opened in the UI. Other authorized checks remain available.

This deliberately accepts that shared aggregates can reveal information about restricted relationships even when checks are redacted. Preventing reverse engineering of those aggregates is outside v1; results are not recalculated per viewer.

The feature is advisory. It does not alter visibility, access approval, publishing or provisioning. The existing read authorization applies to the scorecard and history. Users see when results are pending, stale or unavailable, and visible failed checks link to the Portal information they can improve.

### Scope boundary and direction

The longer-term goal is opinionated, out-of-the-box computational governance based on meaningful metrics. The Portal brings evidence together and explains what it means for a Data Product; it does not become a low-level data-quality execution engine.

FAIR, DAFT/UNIVRS, new external integrations or evidence-ingestion endpoints, contract-target execution, schema drift, security scanning, support metrics, product lifecycle, tooling versions, product-type-specific scoring, custom checks and configurable weights are outside this ADR. Maturity levels are deferred for a future decision. Access-request handling speed is deferred to v2: organizational approval processes can make a universal 24-hour target misleading, and its cohort/recovery logic would increase v1 complexity. Extensible evidence storage does not introduce framework mappings or a customer extension API.

### Confirmation

Implement only this check set, scorecard, automatic invalidation, daily reconciliation and history. Add the introduced terms to the project glossary with the implementation. Validate the rules against representative products before release. The [implementation reference](./reference/0033-computational-governance-v1-implementation.md) describes the data model, input dependencies and validation cases.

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
* Bad, because later frameworks or integrations still need new interpretation rules and refresh behavior; flexible evidence storage does not supply those.

### External governance integration first

* Good, because specialist systems can provide deeper evidence.
* Bad, because it delays value until an integration and an interpretation policy exist.
* Bad, because products without those integrations start with little useful feedback.

### Input-driven refresh versus scheduled-only or API-triggered refresh

* Good, because users see the effect of Portal changes without waiting for a schedule or explicitly requesting a refresh.
* Bad, because every relevant write path needs reliable invalidation, retries and downstream propagation.
* Bad, because time-based checks still need a schedule; writes alone cannot keep results current.
* Scheduled-only evaluation is simpler but leaves results stale between runs. More frequent runs increase cost; an API trigger adds authorization and concurrency handling and leaves callers responsible for requesting an early refresh.

### Structured results with JSON evidence versus fully relational evidence or JSON snapshots

* Good, because scores and fractions remain directly queryable and constrained, unlike a single JSON snapshot.
* Good, because typed evidence supports additional checks without a table or migration per evidence shape, including checks that are not count-based.
* Good, because a shared reference model keeps authorization independent of check-specific evidence.
* Bad, because evidence queries across products require check-specific JSON expressions, and application validation remains essential.
* Bad, because historical metadata and evidence readers must be retained as assessment revisions accumulate.
* Fully relational evidence offers SQL constraints and simpler reporting, but does not replace application-level validation of check semantics. Historical resource IDs deliberately have no live foreign keys, and immutable history still needs old evidence shapes. For v1's evaluation-at-a-time reads, separate evidence tables add coupling without enough benefit. A relational reference index can be added if future queries need SQL-level resource filtering.
