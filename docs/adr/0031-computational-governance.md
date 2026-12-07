# Evaluate Data Product governance with shared checks, scores and levels

**Status:** Proposed

## Context and Problem Statement

The Portal holds information about a Data Product's governance in several places. Producers and consumers need an explainable assessment of that information and a way to see how it changes over time.

The first version needs a weighted score and a governance level. Checks will be added and changed as the Portal gains more information, without requiring a new scoring system or presenting rule changes as product improvements.

This ADR shows how the Portal will evaluate checks and use them for both a score and a level, while allowing the assessment to evolve?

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

## Decision Outcome

**Chosen options:** *Shared checks* and *daily evaluation*.

The score gives partial credit; a level requires specific checks to pass. A high score cannot compensate for a missing level requirement. Checks run daily in a separate background task, limiting operational cost and complexity at the expense of freshness.

### Checks, score and levels

* Checks are defined in Portal code. Each has a stable identity and a versioned definition and returns an explainable outcome and, when defined, an earned fraction. The same result is used for both score and level. Adding a check requires a deployment, but does not require changing either calculation.
* Admins configure weights portal-wide, outside the Portal UI. The score is `100 × sum(weight × earned fraction) / sum(weight)`, over the included checks. A full pass earns 1, a failure earns 0, and a partial result earns a fraction between 0 and 1. Which checks are included when evidence is missing remains open.
* Levels and their required checks are fixed in the first version. Levels are cumulative: a Data Product earns a level only when all checks required by that level and lower levels pass fully. Configurable levels may follow later.
* An evaluation error is not a failed check. The Portal reports the error and does not publish a new score or level for that Data Product. The last completed result, if any, remains identifiable as older.

For example, a consumption check could compare the number of distinct Consuming Data Products with a target of five, using `min(count / 5, 1)` as its earned fraction. Three Consuming Data Products earn `0.6`: with a weight of 10 out of a total weight of 100, the check contributes 6 percentage points to the score. It is partial and does not satisfy a level requiring it. Five or more earn `1` and pass. The counting and partial-credit rules are illustrative and remain to be decided.

### Dependencies

Upstream stability requires upstream Data Products to be Trusted or above. A Data Product in a dependency cycle fails this check, with an explanation: otherwise products in the cycle could justify each other's Trusted level without a starting point. Products depending on them are evaluated against that result. If an upstream evaluation fails, downstream products use its last completed level; the error does not itself affect their scores or levels. This does not change Input Port requests or grants; blocking dependency cycles may be considered separately.

### History and visibility

Store daily results, evidence, scores, levels and the versions of checks and weights used. Mark rule changes in the history view so they are not mistaken for changes to a Data Product. This preserves the original explanation and permits recalculation when the necessary historical results are available. A new check cannot be evaluated for the past unless the required historical evidence exists; missing results must not be presented as known results.

Anyone who can see a Data Product can see its aggregate score and level. Checks the viewer cannot access are redacted, including their outcomes, contributions and evidence. The same aggregate is shown to all viewers, accepting that its value or changes over time may reveal information about restricted relationships.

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

## Open Questions

1. **Missing and inapplicable evidence:** Which cases fail a check, and which are excluded? Suggested: fail checks when expected evidence is missing; exclude genuinely inapplicable checks from the score and level requirements. This would require adjusting the cumulative-level rule above. Define the cases, including an upstream Data Product without a completed evaluation.
2. **History under changed rules:** Show scores as evaluated, recalculate with current rules, or show both? Suggested: retain original scores and offer a recalculated view where compatible historical evidence exists; mark other points unavailable rather than infer missing results.
3. **Configuration and check semantics:** How are weights deployed and validated, and how are check rules defined? Suggested: deploy a versioned portal-wide configuration outside the UI, validate it before use, and version each check's evidence and partial-credit rules with its code.
4. **Operations:** Checks run in a separate background task, and downstream products use the last completed upstream level after an error. Decide the scheduler, retention, initial evaluation and retries.
5. **Disclosure:** Total score and level remain visible; inaccessible checks are redacted. Define how each check's visibility is determined, including historical evidence and deleted resources.
