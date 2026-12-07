# Evaluate Data Product governance with shared checks, scores and levels

**Status:** Proposed

## Context and Problem Statement

The Portal holds information about a Data Product's governance in several places. Producers and consumers need an explainable assessment of that information and a way to see how it changes over time.

The first version needs a weighted score and a governance level. Checks will be added and changed as the Portal gains more information, without requiring a new scoring system. History must distinguish rule changes from product improvements.

This ADR shows how the Portal will evaluate checks and use them for both a score and a level, while allowing the assessment to evolve.

## Key trade-offs and discussion points

* **Storage:** Evaluations and check results use separate rows with explicit columns; only evidence uses JSON. This makes scores and check results easier to query, at the cost of more rows and writes.
* **History:** Daily results retain their original rules; historical recalculation is deferred to v2. A change in rules can therefore change the trend without a change to the Data Product.
* **Request speed:** Late responses count against the product but age out of the metric, so it can improve over time.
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
3. **Scheduled and manual:** evaluate on a schedule and allow users to request a refresh.

### Evaluation storage

1. **JSON snapshots:** store each evaluation and its check results together in JSON.
2. **Structured results:** store evaluations and their check results in separate rows with explicit columns; use JSON for evidence.

## Decision Outcome

**Chosen options:** *Shared checks*, *daily evaluation* and *structured results*.

The score gives partial credit; a level requires specific checks to pass. A high score cannot compensate for a missing level requirement. Checks run daily in a separate background task, limiting operational cost and complexity at the expense of freshness.

Store evaluations and check results in separate rows. Scores, levels, check versions, weights and results use explicit columns; variable evidence uses JSON. This keeps checks queryable without separate tables for code-defined check definitions or policies.

### Checks, score and levels

* Checks, their thresholds and their logic are controlled in Portal code and are not customizable in the first version. Each has a stable identity and a versioned definition and returns evidence and, when defined, an earned fraction. Pass, partial or fail is derived from that fraction, rather than stored separately. The same result is used for both score and level. Adding a check requires a deployment, but does not require changing either calculation.
* Admins configure weights portal-wide, outside the Portal UI. The score is `100 × sum(weight × earned fraction) / sum(weight)`, over applicable checks. A full pass earns 1, a failure earns 0, and a partial result earns a fraction between 0 and 1.
* Missing expected evidence fails the check. Inapplicable checks are excluded from the score and level requirements. If no applicable checks have positive weight, the score is unavailable rather than zero.
* Levels and their required checks are fixed in the first version. Levels are cumulative: each level must have at least one applicable gate, and every applicable gate at that level and lower levels must pass fully. A partial result does not pass. When a level has no applicable gates, do not advance through it; retain the highest verified lower level, or show no level if none is verified. Configurable levels may follow later.
* An unknown required check makes the score and level unavailable, not failed. An unknown check with positive weight also makes the score unavailable; if it is not a level gate, it does not affect the level.
* An evaluation error is not a failed check. The Portal reports the error and does not publish a new score or level for that Data Product. The last completed result, if any, remains identifiable as older. Missing expected evidence is a failed check, not an evaluation error; contradictory evidence or evidence insufficient to justify a claimed fraction is an error.

For example, a consumption check could compare the number of distinct Consuming Data Products with a target of five, using `min(count / 5, 1)` as its earned fraction. Three Consuming Data Products earn `0.6`: with a weight of 10 out of a total weight of 100, the check contributes 6 percentage points to the score. It is partial and does not satisfy a level requiring it. Five or more earn `1` and pass. The counting and partial-credit rules are illustrative and remain to be decided.

### Dependencies

Upstream stability requires upstream Data Products to be Trusted or above. A Data Product in a dependency cycle fails this check, with an explanation: otherwise products in the cycle could justify each other's Trusted level without a starting point. Products depending on them are evaluated against that result. If an upstream evaluation fails, downstream products use its last completed level; the error does not itself affect their scores or levels. If an upstream has no completed level, upstream stability is unknown, making the downstream score and level unavailable. This does not change Input Port requests or grants; blocking dependency cycles may be considered separately.

### History and visibility

Store daily results, evidence, scores, levels and the versions of checks and weights used. Each completed evaluation is immutable: changes to checks or weights apply to future evaluations only. The history view shows the original results and marks rule changes so they are not mistaken for changes to a Data Product.

Recalculating or backfilling historical results is deferred to v2. A new or changed check cannot be evaluated for the past.

Anyone who can see a Data Product can see its aggregate score and level when available. Checks the viewer cannot access are redacted, including their outcomes, contributions and evidence. The same aggregate is shown to all viewers. We accept that totals and changes over time can reveal the presence or state of restricted relationships; redaction does not eliminate this inference risk.

### Confirmation

Implement daily evaluation, persisted results, portal-wide weights, scores, levels and history. Validate calculations, dependency cycles, failures and visibility. The [implementation reference](./reference/0031-computational-governance-implementation.md) proposes the check contract, database schema and handling of rule changes.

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

### Scheduled and manual evaluation

* **Good, because** users can see the effect of changes sooner.
* **Bad, because** concurrent refreshes, rate limits and authorization need additional handling.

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
