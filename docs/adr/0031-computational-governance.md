# Evaluate Data Product governance with shared checks, scores and levels

**Status:** Proposed

## Context and Problem Statement

The Portal holds information about a Data Product's governance in several places. Producers and consumers need an explainable assessment of that information and a way to see how it changes over time.

The first version needs a weighted score and a governance level:

* **Check:** Code-defined logic that evaluates one aspect of a Data Product and produces a result, such as the fraction earned and the evidence explaining it.
* **Evidence:** Facts supporting a result, such as an observed count and its target. These are not necessarily the original data sent to the Portal.
* **Pillar:** A presentation group for related checks. It does not have a separate weight.
* **Weighted score:** A percentage combining applicable check results, giving some checks more influence than others.
* **Governance level:** The highest level whose applicable requirements, and those of all lower levels, are fully met. The initial levels, in order, are Registered, Discoverable, Trusted and Adopted.
* **Evaluation:** A point-in-time assessment of a Data Product. It records the score, level and individual check results.

For example, if three of five targeted Consuming Data Products earn a consumption check 60% of its 10 points and all other checks earn their 90 points, the score is 96%. If the consumption check is required for Adopted, the Data Product remains Trusted, assuming it meets all lower-level requirements. The target and weights are illustrative.

Checks will be added and changed as the Portal gains more information, without requiring a new scoring system. History must distinguish changes to check definitions, weights and level requirements from product improvements.

The Portal already accepts Open Data Contract Standard (ODCS) documents and stores schema information for Output Ports. Schema checks can use that information, but ingestion does not retain contract-defined quality rules or service-level targets. The Portal also stores separately submitted quality summaries, but cannot establish from them whether contract-defined targets were met. See [schema information](../docs/developer-guide/schema-information.md).

ODCS can describe quality metrics and thresholds, for example a maximum number of null values. A future governance check could assess measured results against such targets, rather than only checking whether a contract exists. This requires the relevant contract definitions and measurements or externally evaluated results; it is not part of the initial checks decided here.

This ADR shows how the Portal will evaluate checks and use them for both a score and a level, while allowing the assessment to evolve.

## Key trade-offs and discussion points

* **Storage:** Evaluations and check results use separate rows with explicit columns; only evidence uses JSON. Evidence is the facts used to explain a result, such as the number of Consuming Data Products and the target, not the original API payload. This makes scores and check results easier to query, at the cost of more rows and writes.
* **History:** Daily and API-triggered results record the check versions, weights and level requirements used at the time; historical recalculation is deferred to v2. Changing any of these can change the trend without a change to the Data Product.
* **Request speed:** Overdue Input Port requests count against the Data Product, including after a late response. Once both the request and its late response are more than 30 days old, it no longer affects the metric, so the score can improve.
* **Visibility:** Everyone who can see a Data Product sees its aggregate score and level when available. This deliberately accepts that aggregates may reveal restricted relationships.
* **Open details:** Each check's evidence and partial-credit formula, weight configuration, scheduling and check visibility still need to be defined.

## Decision Drivers

* Explain the result and how to improve it.
* Add checks without duplicating score and level logic.
* Support portal-wide weights without over-customization.
* Make historical results interpretable when checks or weights change.
* Avoid circular governance calculations without changing Input Port rules.
* Respect existing resource visibility.

## Considered Options

### Score and level

1. **Independent calculations:** implement checks separately for the score and level.
2. **Shared checks:** evaluate each check once and derive the score and level from its result.
3. **Score bands:** derive the level from the weighted score alone.

### Evaluation frequency

1. **Daily:** evaluate on a daily schedule.
2. **Hourly:** evaluate on an hourly schedule.
3. **Scheduled and API-triggered:** evaluate on a schedule and allow an authorized caller to request a refresh.
4. **Event-driven:** reevaluate when relevant Portal data changes, with scheduled evaluation for time-based checks and reconciliation.

### Evaluation storage

1. **JSON snapshots:** store each evaluation and its check results together in JSON.
2. **Structured results:** store evaluations and their check results in separate rows with explicit columns; use JSON for evidence.

## Decision Outcome

**Chosen options:** *Shared checks*, *scheduled and API-triggered evaluation* and *structured results*.

The score gives partial credit; a level requires specific checks to pass. A high score cannot compensate for a missing level requirement. Checks run daily in a separate background task. An authorized caller can also request an asynchronous evaluation of one Data Product through the API and check its status.

The trigger, `POST /v2/data_products/{id}/governance/evaluations`, requires permission to update the Data Product. The caller can check its status through `GET /v2/data_products/{id}/governance/evaluations/{evaluation_id}`, subject to Data Product read access. Producers can call the trigger after pushing source information such as schemas and quality results; those uploads do not automatically trigger evaluations. An API-triggered evaluation does not automatically refresh downstream Data Products.

Store evaluations and check results in separate rows. Scores, levels, check versions, weights and results use explicit columns; variable evidence uses JSON. This keeps checks queryable without separate tables for code-defined check definitions or policies.

### Checks, score and levels

* Checks, their thresholds and their logic are controlled in Portal code and are not customizable in the first version. Each has a stable identity and a versioned definition and returns evidence and, when defined, an earned fraction. Pass, partial or fail is derived from that fraction, rather than stored separately. The same result is used for both score and level. Adding a check requires a deployment, but does not require changing either calculation.
* Admins configure weights portal-wide, outside the Portal UI. The score is `100 × sum(weight × earned fraction) / sum(weight)`, over applicable checks. A full pass earns 1, a failure earns 0, and a partial result earns a fraction between 0 and 1.
* Missing expected evidence fails the check. Inapplicable checks are excluded from the score and level requirements. If no applicable checks have positive weight, the score is unavailable rather than zero.
* Levels and their required checks are fixed in the first version. Levels are cumulative: each level must have at least one applicable gate, and every applicable gate at that level and lower levels must pass fully. A partial result does not pass. When a level has no applicable gates, do not advance through it; retain the highest verified lower level, or show no level if none is verified. Configurable levels may follow later.
* An unknown required check makes the score and level unavailable, not failed. An unknown check with positive weight also makes the score unavailable; if it is not a level gate, it does not affect the level.
* An evaluation error is not a failed check. The Portal reports the error and does not publish a new score or level for that Data Product. The last completed result, if any, remains identifiable as older. Missing expected evidence is a failed check, not an evaluation error; contradictory evidence or evidence insufficient to justify a claimed fraction is an error.

In the consumption example above, the earned fraction is `min(count / 5, 1)`. Three Consuming Data Products earn `0.6`; five or more earn `1`. The counting and partial-credit rules are illustrative and remain to be decided.

### Dependencies

Upstream stability requires upstream Data Products to be Trusted or above. A Data Product in a dependency cycle fails this check, with an explanation: otherwise products in the cycle could justify each other's Trusted level without a starting point. Products depending on them are evaluated against that result. If an upstream evaluation fails, downstream products use its last completed level; the error does not itself affect their scores or levels. If an upstream has no completed level, upstream stability is unknown, making the downstream score and level unavailable. This does not change Input Port requests or grants; blocking dependency cycles may be considered separately.

An API-triggered evaluation uses the latest completed upstream levels. Downstream products pick up a changed level at their next daily or API-triggered evaluation.

### History and visibility

Store each completed daily or API-triggered evaluation, its evidence, score, level, check versions and weights. Each completed evaluation is immutable: changes to checks or weights apply to future evaluations only. The history view shows the original results and marks rule changes so they are not mistaken for changes to a Data Product.

Recalculating or backfilling historical results is deferred to v2. A new or changed check cannot be evaluated for the past.
An API trigger creates a new evaluation of the current state; it does not change an earlier result.

Check versions describe the evaluation logic, not the Data Product. The Portal's current Data Product model has no product version; each evaluation records the result and supporting evidence observed at its evaluation time, not a complete versioned snapshot of the product. How future Data Product or Output Port versions relate to evaluations remains open.

Anyone who can see a Data Product can see its aggregate score and level when available. Checks the viewer cannot access are redacted, including their outcomes, contributions and evidence. The same aggregate is shown to all viewers. We accept that totals and changes over time can reveal the presence or state of restricted relationships; redaction does not eliminate this inference risk.

### Confirmation

Implement daily and API-triggered evaluation, persisted results, portal-wide weights, scores, levels and history. Validate calculations, concurrent triggers, dependency cycles, failures and visibility. The [implementation reference](./reference/0031-computational-governance-implementation.md) proposes the check contract, database schema and handling of rule changes.

## Pros and Cons of the Options

### Independent calculations

* **Good, because** the score and level can evolve independently.
* **Bad, because** checks are duplicated and can disagree.

### Shared checks

* **Good, because** one result explains both views and new checks use the same calculation.
* **Good, because** code-defined checks can be tested and versioned with the Portal.
* **Bad, because** adding a check requires a deployment rather than an administrative configuration change.
* **Bad, because** versioned results and configuration add storage and operational complexity.
* **Bad, because** upstream dependencies and visibility-aware evidence require careful handling.

### Score bands

* **Good, because** levels are simple to calculate.
* **Bad, because** points can compensate for a missing requirement, so a level cannot promise that particular checks passed.

### Daily evaluation

* **Good, because** it limits evaluation cost and avoids a refresh workflow.
* **Bad, because** results can be up to a day old, or older after an evaluation error.

### Hourly evaluation

* **Good, because** results reflect changes sooner.
* **Bad, because** it increases evaluation frequency and cost without eliminating stale results.

### Scheduled and API-triggered evaluation

* **Good, because** producers and pipelines can see the effect of changes sooner.
* **Bad, because** concurrent refreshes, rate limits, authorization and additional history entries need handling.

### Event-driven evaluation

* **Good, because** results can reflect a change sooner than the next daily run.
* **Bad, because** it needs reliable events for all relevant changes, retries, and reevaluation of affected downstream products.
* **Bad, because** time-based checks can change without an event, so scheduling is still needed. Event-triggered results also need a history policy alongside daily snapshots.

### JSON snapshots

* **Good, because** one row holds the evaluation and its explanation without coordinating several tables.
* **Bad, because** filtering or aggregating checks across Data Products needs JSON queries and potentially specialized indexes.
* **Bad, because** check-level constraints need more application logic.

### Structured results

* **Good, because** scores, levels and check results can be filtered, indexed and constrained as columns.
* **Good, because** variable evidence remains flexible without separate tables for check definitions or policies.
* **Bad, because** storing an evaluation needs a second table and more rows and writes.

## Open Questions

1. **Check semantics:** Define which evidence is expected or inapplicable for each check, and its partial-credit formula.
2. **Configuration:** How are weights deployed and validated? Suggested: deploy a versioned portal-wide configuration outside the UI and validate it before use.
3. **Operations:** Decide the scheduler, retention, initial evaluation and retries.
4. **Disclosure:** Total score and level remain visible; inaccessible checks are redacted. Define how each check's visibility is determined, including historical evidence and deleted resources.
5. **Future customization:** If checks or thresholds become customizable, decide who can change them, how their versions and scope are recorded, and how results remain comparable across rule changes. Custom check implementations and their security implications would need a separate decision.
6. **Product versioning:** If Data Product or Output Port versioning is introduced, decide how evaluations and their history are associated with versions. See [ADR-0017](./0017-versioning.md).
7. **Contract-defined targets:** Should governance use contract-defined metrics and targets, externally evaluated results, or both? Decide how to identify the relevant contract version, handle missing or stale results, and compare products whose targets differ.
8. **Request speed:** Should this check be included in the first version or deferred to keep the initial implementation lean?
