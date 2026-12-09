# Computational Governance

**Status:** Proposed

## Context and Problem Statement

The Portal should offer useful computational governance out of the box: help producing teams see what to improve and help consumers understand how well a Data Product is documented, exposed, maintained and reused. Teams should not first have to choose a framework, configure a policy or integrate another service to get an assessment.

This first version covers documentation, interoperability, reliability and reuse, with an explainable score, maturity levels and history. It assesses information the Portal already manages. It does not certify the underlying data or implement a general governance framework.

The decision is to ship a concrete set of Portal-owned checks, not an empty engine into which customers must put their own rules. Additional metrics are an expected extension: new checks and evidence shapes should not require redesigning storage. This does not require customer configuration or a general check framework.

### What we can assess today

| Information already in Portal | Useful v1 assessment | What it cannot establish |
|---|---|---|
| Data Product description, About and usage instructions | Whether documentation is present | Whether the explanation is accurate or useful |
| Output Ports, Technical Asset configurations and approved links | Whether published data has configured resources behind it | Whether a resource exists, contains data or is reachable |
| Stored Output Port schema objects and properties | Schema presence, declared types and property descriptions | Whether the schema matches the actual data |
| Submitted Output Port quality summaries | Whether the latest reported quality statuses are passing | Independent verification of quality tests or contract targets |
| Input Ports and their grants | Active consumption and upstream relationships | Actual query activity (maybe through usage) or business value |
| Governance results introduced by this feature | Whether upstream products meet the Portal's Trusted requirements | Independent proof of upstream data quality |

Schema information can already be ingested from a [Bitol Open Data Contract Standard (ODCS) document](../docs/developer-guide/schema-information.md). V1 also uses quality summaries already submitted through the [existing quality-reporting API](../docs/developer-guide/data-quality-information.md). It does not require a new integration, execute quality tests or evaluate contract-defined rules. Products without submitted quality reports still receive the other checks.

## Key trade-offs

* Ship a fixed, useful policy without setup, accepting that its checks and targets will not suit every product.
* Measure Portal documentation, relationships and reported quality statuses, not independently verified data quality or availability.
* Keep score, four levels and history, accepting the scheduling and dependency handling they require.
* Derive score and level from the same check results; a high score cannot compensate for a missing level requirement.
* Store evaluations and check results relationally, with typed JSON evidence for each check; accept application-level evidence validation and less convenient SQL reporting in return for adding evidence shapes without schema migrations.
* Preserve the rules used by each evaluation; rule changes can alter the trend without any change to the Data Product.
* Extend through reviewed Portal changes, keeping evidence storage independent of the initial check set without building a configurable framework.

## Decision Drivers

* Deliver a useful assessment without extra configuration or new integrations.
* Make the initial checks and their limitations explicit.
* Show concrete improvements, not an unexplained grade.
* Refresh results when their inputs change.
* Keep score, maturity requirements and history understandable.
* Leave room for evidence-backed additions without building a configurable framework.

## Considered Options

### Assessment policy

1. **Configurable governance engine:** let deployments supply checks, thresholds, weights and frameworks.
2. **Built-in Portal assessment:** ship one opinionated check set and scoring policy using Portal information.
3. **External governance integration first:** depend on external frameworks or measurement systems for the initial scorecard.

### Score and level

1. **Independent calculations:** evaluate requirements separately for the score and level.
2. **Shared checks:** evaluate each check once and derive both score and level from that result.
3. **Score bands:** derive the level from the weighted score alone.

### Evaluation frequency

1. **Scheduled only:** evaluate daily or hourly.
2. **Scheduled and API-triggered:** also let an authorized caller request a refresh.
3. **Input-driven with daily reconciliation:** automatically refresh affected products after Portal changes, and reconcile time-based changes daily.

### Evaluation storage

1. **JSON snapshots:** store the evaluation and all its check results together in JSON.
2. **Structured results with JSON evidence:** use columns for evaluations and check results, with a check-specific JSON evidence payload.
3. **Structured results and evidence:** also store counts, targets, quality statuses, upstream observations and resource references relationally.

## Decision Outcome

**Chosen options:** *Built-in Portal assessment*, *shared checks*, *input-driven with daily reconciliation* and *structured results with JSON evidence*.

Ship a Scorecard tab on every Data Product page with the checks below, a weighted score, a maturity level and history. The Portal team owns the checks, thresholds, weights and level requirements in code. All checks have weight 1 in v1. There is no administrator setup, check plugin system or custom policy.

### Initial checks

A check evaluates one requirement. Its earned fraction ranges from 0 to 1; evidence records the facts that explain it, such as a count, target and affected Output Ports. Areas group checks for display and have no separate weight.

Each check has a stable key and an implementation in Portal code, without an individual version. Evaluate it once per assessment and use its result for both score and level. Pass, partial and fail derive from the fraction rather than being stored separately. Adding a check requires a Portal deployment, not a new scoring implementation or a separate policy-activation step.

Only active Output Ports are included. An active consumer or upstream relationship has a currently valid, non-revoked approved grant; pending requests alone do not count. Consumption counts distinct other Data Products, not Explorations or individual users.

| Area | Check | Full pass and partial credit | First required level |
|---|---|---|---|
| Documentation | Description | Non-empty Data Product description; otherwise 0 | Registered |
| Documentation | About | Non-empty readable About content; otherwise 0 | Discoverable |
| Documentation | Usage instructions | Non-empty readable Data Product usage instructions; otherwise 0 | Discoverable |
| Interoperability | Published Output Port | At least one active Output Port; otherwise 0 | Registered |
| Interoperability | Configured resources | Fraction of active Output Ports with an approved link to at least one active, configured Technical Asset | Registered |
| Interoperability | Schema present | Fraction of active Output Ports with a schema containing at least one property | Trusted |
| Interoperability | Property types | Fraction of stored properties with a declared logical or physical type, including nested properties | Trusted |
| Interoperability | Property descriptions | Fraction of stored properties with a non-empty description, including nested properties | Trusted |
| Reliability | Reported quality | Fraction of reported active Output Ports whose latest overall quality status is `success` | Score only |
| Reliability | Upstream stability | Fraction of distinct upstream Data Products at Trusted or above | Trusted |
| Reuse | Active consumption | At least one active Consuming Data Product; otherwise 0 | Adopted |
| Reuse | Reuse target | `min(distinct_active_consuming_products / reuse_target, 1)` | Adopted |

These are the v1 checks, portal will ship the implementation.

The numerical reuse target is a positive, Portal-owned constant to validate during implementation against representative products and user feedback. Five is illustrative, not an agreed threshold. Active consumption passes with one Consuming Data Product; three in the worked example is an observed count, not a minimum. V1 does not introduce different scoring policies for source-aligned and consumer-aligned products, so reuse is an indicator rather than a universal measure of product value.

For products without active Output Ports, the published-Output-Port check fails; resource and schema checks are inapplicable. If active Output Ports exist but no properties are stored, property-type and property-description checks fail. No active upstreams makes upstream stability inapplicable. Zero consumers is a failure, not an exclusion.

Reported quality uses only active Output Ports with a submitted summary; ports without reports are excluded from this check. If none have reports, the check is inapplicable. Only `success` earns credit; `warning`, `failure`, `error` and `unknown` do not demonstrate passing quality. The check affects the score, not maturity requirements. It reflects the latest submitted status, not report freshness, test coverage or independently verified quality.

### Score and maturity

The score is `100 * sum(weight * earned_fraction) / sum(weight)` across applicable checks. A partial result earns points but does not pass a maturity requirement. Missing expected information fails; it is not inapplicable.

Inapplicable checks are excluded from both the score and level requirements. If no applicable checks have positive weight, the score is unavailable, not zero. An unknown required check makes score and level unavailable; an unknown positively weighted check that is not required for a level makes only the score unavailable.

Levels are cumulative:

* Registered: description, published Output Port and configured resources pass.
* Discoverable: Registered plus About, usage instructions and schema presence pass.
* Adopted: Discoverable plus active consumption and the reuse target pass.
* Trusted: Trusted plus property types, property descriptions and applicable upstream stability pass.


Each level must have at least one applicable requirement. An empty level cannot be skipped: retain the highest verified lower level, or show no level if none is verified. Trusted describes these Portal checks; it is not a data-quality certification or a guarantee of passing quality reports.

For example, using an illustrative reuse target of five, with all 12 checks applicable, 11 passing and three Consuming Data Products, the score is `100 * 11.6 / 12 = 96.7%`. The product remains Discoverable because the partial reuse target does not pass Adopted.

### Updating results

Relevant Portal writes, including submitted quality-summary changes, automatically invalidate the affected products' assessments. Evaluation happens asynchronously after the write commits, using current Portal state. A daily reconciliation run also evaluates products: grant validity can change without a write. Neither a public refresh endpoint nor a new external evidence endpoint is part of v1.

One active background worker processes a queue of affected products sequentially. A product's upstream assessment must be processed first because its level affects the product's result; parallel workers would need additional dependency coordination. When an upstream level or its availability changes, reevaluate affected downstream products. Output Port or relationship changes also invalidate consuming products, even when the producer's level stays unchanged. Dependency-graph changes conservatively invalidate all products so cycle membership is refreshed without incremental graph tracking.

A dependency cycle fails upstream stability for its members; this does not block creating Input Ports. Evaluate the graph without recursively calling score calculations.

An upstream with no completed evaluation or an unknown level makes upstream stability unknown, so the dependent score and level are unavailable. This uncertainty propagates through further downstream products, even when an intermediate evaluation completed. Distinguish a known result with no earned level, which fails the Trusted requirement, from an unknown level caused by missing required knowledge.

Evaluation errors retain the last completed result as stale rather than publishing a failure-shaped score. If an upstream evaluation errors, its last completed assessment remains usable, preserving whether its level was known or unknown, with its age visible.

Missing expected information is a failed check, not an evaluation error. Contradictory evidence or evidence insufficient to justify a claimed fraction is an evaluation error: report it without publishing a new score or level.

### History, visibility and compatibility

An evaluation is a point-in-time assessment. Store evaluations and check results in separate rows with explicit columns for score, level, assessment revision, earned fraction, reason and input observation time. Store each check's evidence in JSONB, validated against a typed model selected by its check key and assessment revision. Counts, targets, reported quality and upstream observations belong in those check-specific models rather than dedicated tables.

Every evidence model includes the same typed resource-reference list for authorization. Capture all resources needed to explain the result, not only failures. Authorization uses this common list, not check-specific JSON traversal. SQL constraints protect result columns; application validation checks evidence types, ranges and consistency with the earned fraction. Both are needed regardless of storage format because check semantics live in code.

Evidence records the facts used at evaluation time, not necessarily the original API payload. It must remain meaningful after live metadata or relationships change. Deleting a referenced resource must not erase the historical observation; inability to authorize that resource instead redacts the check on read. The database stores results and supporting facts, not executable checks or configurable policies.

Each completed evaluation records one `assessment_revision` for the complete built-in assessment, alongside its evidence, score and level. Code retains immutable assessment descriptions keyed by revision: check keys, display metadata, weights, level requirements and level names. This avoids copying the same definitions into every result while preserving their historical meaning. Increment the revision when checks are added or removed, evidence interpretation, calculation semantics, thresholds, weights or level requirements change, or a behavior-changing bug is fixed. An unrelated Portal release does not change it.

Results are immutable; changes apply to future evaluations and revision changes are marked in history. Stored facts explain the old result, while the revision identifies changes in meaning that those facts alone cannot show. Retain the lightweight historical descriptions and evidence readers, not runnable old evaluators. Never interpret old results using the current assessment's definitions. There are no separately versioned checks, selectable policy versions or activation workflow.

Historical recalculation and backfilling are not in v1: current information cannot substitute for historical evidence or relationships that were not captured. Results belong to the existing Data Product identity. Their evidence is not a complete product snapshot. Association with future Data Product or Output Port versions requires a separate decision; see [ADR-0017](./0017-versioning.md).

Anyone who can see a Data Product can see its aggregate score and level. A check is fully redacted if the viewer cannot access any resource needed to explain it, including historical or deleted resources that can no longer be authorized. Its fraction, counts (such as Input Ports or Consuming Data Products), contribution, resource references and links are not returned, and the check cannot be opened in the UI. Other authorized checks remain available.

This deliberately accepts that shared aggregates can reveal information about restricted relationships even when checks are redacted. Preventing reverse engineering of those aggregates is outside v1; results are not recalculated per viewer.

The feature is advisory. It does not alter visibility, access approval, publishing or provisioning. The existing read authorization applies to the scorecard and history. Users see when results are pending, stale or unavailable, and visible failed checks link to the Portal information they can improve.

### Scope boundary and direction

The longer-term goal is opinionated, out-of-the-box computational governance based on meaningful metrics. The Portal brings evidence together and explains what it means for a Data Product; it does not become a low-level data-quality execution engine.

FAIR, DAFT/UNIVRS, new external integrations or evidence-ingestion endpoints, contract-target execution, schema drift, security scanning, support metrics, product lifecycle, tooling versions, product-type-specific scoring, custom checks and configurable weights or levels are outside this ADR. Access-request handling speed is deferred to v2: organizational approval processes can make a universal 24-hour target misleading, and its cohort/recovery logic would increase v1 complexity. Extensible evidence storage does not introduce framework mappings or a customer extension API.

### Confirmation

Implement only this check set, scorecard, levels, automatic invalidation, daily reconciliation and history. Add the introduced terms to the project glossary with the implementation. Validate the rules against representative products before release. The [implementation reference](./reference/0033-computational-governance-v1-implementation.md) describes the data model, input dependencies and validation cases.

## Pros and Cons of the Options

### Configurable governance engine

* Good, because it can accommodate deployment-specific policies.
* Bad, because customers must design and configure governance before getting value.
* Bad, because policy versioning, plugin execution and configuration increase the first release's scope.

### Built-in Portal assessment

* Good, because existing products get an assessment without extra setup.
* Good, because a fixed policy can be explained, tested and improved by the Portal team.
* Bad, because documentation presence and configured resources are proxies, not proof of data quality.
* Bad, because grant validity and upstream assessments still require scheduling and dependency handling.
* Bad, because fixed targets will not suit every product; future evidence may justify changing them.
* Bad, because later frameworks or integrations still need new interpretation rules and refresh behavior; flexible evidence storage does not supply those.

### External governance integration first

* Good, because specialist systems can provide deeper evidence.
* Bad, because it delays value until an integration and an interpretation policy exist.
* Bad, because products without those integrations start with little useful feedback.

### Shared checks versus independent calculations or score bands

* Good, because one check result explains both score and level without duplicated logic.
* Good, because levels guarantee specific requirements passed; unrelated points cannot compensate.
* Bad, because assessment revisions and cumulative level requirements need more bookkeeping than score bands.

### Input-driven refresh versus scheduled-only or API-triggered refresh

* Good, because users see the effect of Portal changes without waiting for a schedule or explicitly requesting a refresh.
* Bad, because every relevant write path needs reliable invalidation, retries and downstream propagation.
* Bad, because time-based checks still need a schedule; writes alone cannot keep results current.
* Scheduled-only evaluation is simpler but leaves results stale between runs. More frequent runs increase cost; an API trigger adds authorization and concurrency handling and leaves callers responsible for requesting an early refresh.

### Structured results with JSON evidence versus fully relational evidence or JSON snapshots

* Good, because scores, levels and fractions remain directly queryable and constrained, unlike a single JSON snapshot.
* Good, because typed evidence supports additional checks without a table or migration per evidence shape, including checks that are not count-based.
* Good, because a shared reference model keeps authorization independent of check-specific evidence.
* Bad, because evidence queries across products require check-specific JSON expressions, and application validation remains essential.
* Bad, because historical metadata and evidence readers must be retained as assessment revisions accumulate.
* Fully relational evidence offers SQL constraints and simpler reporting, but does not replace application-level validation of check semantics. Historical resource IDs deliberately have no live foreign keys, and immutable history still needs old evidence shapes. For v1's evaluation-at-a-time reads, separate evidence tables add coupling without enough benefit. A relational reference index can be added if future queries need SQL-level resource filtering.
