# Computational governance implementation reference

This reference accompanies [ADR-0031](../0031-computational-governance.md). The schema is a proposal; the ADR's open questions remain unresolved.

## Defining a check

Implement checks in Portal code, rather than storing executable rules in the database. A check definition supplies:

* A stable key, definition version and pillar.
* An evaluator that reads the necessary evidence and returns an earned fraction when defined, evidence for the explanation and, where needed, a reason why evidence is missing, inapplicable or unknown.
* The conditions for a full pass and for partial credit, and which evidence is expected or inapplicable.

Evidence consists of the facts needed to explain and authorize the result, not necessarily the original data sent to the Portal. For example, a consumption check can record the observed count, its target and references to contributing resources.

Give a check a new version when its meaning, evidence or scoring changes. The implementation and its persisted definition must agree; changing a weight alone does not require a new check version.

### Code, database and versioning

Checks and their thresholds live in the Portal backend; they are deployed with it and are not configurable separately. A registry in the code lists each check's key, version, metadata and evaluator. For example, in pseudocode:

```text
consumption_v1(product):
  count = count_consuming_data_products(product)
  return fraction = min(count / 5, 1), evidence = {count, target: 5}

checks = {("consumption", 1): consumption_v1}
```

The target of five is part of version 1's code. To change it to ten, change the code and register it as version 2. A change to a shared helper that changes the check's behaviour also requires a new version. Tests and review must ensure that an existing key and version do not silently acquire different behaviour.

Both the daily task and API-triggered evaluations use the registry in their own Portal code:

1. Run the registered evaluators, then calculate the score and level using the configured weights and fixed gates.
2. Store the evaluation and its check results, including the versions, weights and gates used. Changing only a weight does not require a new check version.

The database stores results, not executable checks. No separate check deployment or policy-activation step is needed. During a rolling Portal deployment, an evaluation may run on either release; it records the actual check versions and weights it used. Evaluations must be coordinated across replicas. Old completed results remain readable without keeping old evaluator code runnable.

Admins can configure weights, but cannot customize check definitions, thresholds or level gates in the first version. If these become configurable later, their values and scope must be captured in evaluations. Custom evaluators would also need a decision on execution, authorization and security; the current code registry does not provide that capability.

A pillar groups related checks for presentation, such as discoverability or product lifecycle and maintenance. It does not have a separate weight or affect the score calculation.

The first version uses Portal data for discoverability, interoperability, reliability and consumption checks. The intended initial set includes descriptions and About, Technical Asset configuration, Output Port schemas, quality results, upstream stability, request handling speed, consumption and orphaning. Configuration does not prove that the underlying resource exists or contains data; quality checks use Portal summaries rather than individual test counts. Schema checks can use the schema ingested from an ODCS document; ingestion does not retain quality rules, including those nested within schema objects or properties, or service-level targets.

Contract-defined metrics and targets could inform a future check, but a target alone does not establish whether it was met. Doing so would require retaining the relevant definitions and obtaining measurements or externally evaluated results, including enough information to match results to the applicable contract version. The current quality summaries provide overall and dimension statuses, not per-contract-rule measurements or an association with a contract version. How such checks affect scores and levels remains an open question.

The initial levels follow the lean design: Registered requires description and configured Technical Assets; Discoverable adds About and schema; Trusted adds quality and upstream stability; Adopted adds active consumers and at least five Consuming Data Products. Request handling speed contributes to the score, not a level gate.

### Request handling speed

At evaluation time `T`, include each request once from the union of:

* Input Port requests made after `T - 30 days` and at or before `T - 24 hours`.
* Requests made at or before `T - 30 days` that are still pending.
* Requests made at or before `T - 30 days` and resolved or cancelled late after `T - 30 days`.

Requests less than 24 hours old are excluded. For the included requests:

* Approval or rejection within 24 hours passes; a later decision or an overdue pending request fails.
* Cancellation within 24 hours is excluded; a later cancellation fails.
* An old overdue request continues to fail while pending and for 30 days after a late resolution or cancellation. It then leaves the metric, allowing the score to improve.
* Expiry or revocation of a grant does not change the original request's handling result.

For example, a request made 45 days ago and resolved late today counts as a failure for the next 30 days, then ages out. Compare the percentage passing with a 90% target. The conversion to partial credit remains to be defined; an empty cohort is inapplicable.

## Proposed database schema

Use two tables. Check definitions and evaluators remain in Portal code; there are no separate definition or policy tables.

`governance_evaluations`:

| Field | Purpose |
|---|---|
| `id`, `data_product_id` | Primary key and foreign key to the Data Product. |
| `trigger`, `evaluation_slot` | Whether the evaluation was scheduled or API-triggered; the slot identifies a scheduled run and is null for API triggers. |
| `requested_at`, `evaluated_at`, `evaluation_order` | When evaluation was requested, when it started after acquiring the product lock, and a monotonic order assigned at that point. The latter two are null until evaluation starts. Index by Data Product and evaluation order for current results and history. |
| `status`, `error` | Queued, running, completed or failed; failed attempts report an error and do not replace the last completed result. |
| `score`, `level`, `level_name` | The calculated result. Score and level may be null when unavailable; retain the earned level's name for history. Failed attempts have no score or level. |
| `ruleset_version` | Identifies the version of the Portal's scoring and level rules used for the evaluation. |

`governance_check_results`:

| Field | Purpose |
|---|---|
| `evaluation_id`, `check_key` | Composite primary key; `evaluation_id` is a foreign key to the evaluation. |
| `check_version`, `pillar`, `display_name` | Version and display information recorded for this result. |
| `weight`, `required_level`, `required_level_name` | Weight and, if the check is a gate, its fixed level and name at evaluation time. |
| `earned_fraction`, `evidence_reason` | Result and any reason evidence is missing, inapplicable or unknown. |
| `evidence` | JSONB with the check-specific facts and resource references needed for explanations and visibility. |

Each completed evaluation and its check results are immutable. Publish them together atomically; failed attempts have no published check results. Use a database constraint to allow at most one completed evaluation per Data Product and scheduled slot, while permitting failed attempts, retries and multiple API-triggered evaluations. Serialize evaluations per Data Product across replicas and read the latest completed result by evaluation order, not by request or completion time. Show failures separately. Retention and deletion behaviour remain open.

The Data Product ID identifies the product evaluated, not a product version. Evidence explains the result but is not a complete snapshot from which the Data Product can be reconstructed. If product or Output Port versioning is introduced, its association with evaluations must be designed separately.

Constrain check keys to be unique per evaluation, weights to be non-negative and defined fractions to the range 0–1. Validate a positive total weight and valid level gates before publication. Together, the evaluation and check rows record the ruleset version, check versions, weights and level gates so rule changes can be shown in history. Change the ruleset version when the scoring or level rules change.

Derive fail, partial and pass from an earned fraction of `0`, between `0` and `1`, and `1`, respectively; do not store a separate outcome. Record missing expected evidence with a fraction of `0`; record inapplicable or unknown evidence with a null fraction and a reason distinguishing the two. Evaluation status remains separate and records whether the whole evaluation completed or failed. A completed evaluation may have an unavailable score or level; represent these as null rather than zero.

Evidence must support the fraction. A known absence of expected evidence is a failed check; contradictory evidence or evidence insufficient to justify the claimed fraction is an evaluation error and cannot produce a published result.

Evidence and check details need enough resource references to enforce visibility when read. Do not rely on a stored display name or a previously authorized snapshot to grant access; if a resource needed to authorize a check can no longer be authorized, redact that check. The exact check-visibility rules remain open.

### Example: consumption check

These illustrative rows show a consumption check with a target of five. IDs are shortened. Other checks are omitted; assume their weights total 90, they pass, and the lower levels each have at least one applicable gate.

| Table | Example fields |
|---|---|
| `governance_evaluations` | `id = E1`, `data_product_id = D1`, `status = completed`, `ruleset_version = 1`, `score = 96`, `level = 3`, `level_name = Trusted` |
| `governance_check_results` | `evaluation_id = E1`, `check_key = consumption`, `check_version = 1`, `pillar = product lifecycle and maintenance`, `weight = 10`, `required_level = 4`, `required_level_name = Adopted`, `earned_fraction = 0.6` |

The check's `evidence` JSONB can contain the observed count, target and references needed for visibility:

```json
{
  "count": 3,
  "target": 5,
  "resource_refs": [
    {"type": "output_port", "id": "op1"},
    {"type": "data_product", "id": "dp1"},
    {"type": "data_product", "id": "dp2"},
    {"type": "data_product", "id": "dp3"}
  ]
}
```

With `min(count / 5, 1)`, three Consuming Data Products earn `0.6`. The check contributes 6 points; the omitted checks contribute 90. The score is 96, but the partial check does not pass the level-4 gate. The counting and partial-credit rules are illustrative and remain to be decided.

### Cross-product queries

The scorecard and history read an evaluation and its check-result rows. A query such as “find Data Products with a failing consumption check” selects the latest completed evaluation per visible Data Product and filters the check-result columns. Add indexes when needed. Apply visibility and check redaction when filtering as well as when displaying results, so a filter cannot expose restricted check details. Queries into variable evidence still require JSONB operations.

## Adding or changing a check

1. Add or change the evaluator in Portal code and register its new version, weight and any level gate.
2. Evaluate it for current Data Products in their next daily or API-triggered run. Persist its result alongside the other results and calculate the score and level under the current rules.
3. Keep completed evaluations and their check results unchanged. They show what was reported under the rules in effect at the time.

Historical recalculation and backfilling are deferred to v2. They may require historical evidence, upstream results and dependency relationships that were not captured; current state cannot substitute for them.

## Evaluation and validation

The trigger endpoint requires `DATA_PRODUCT__UPDATE_PROPERTIES`; the status endpoint uses the existing Data Product read authorization and must not expose restricted check details. Persist an accepted request and return its evaluation ID and status so callers can observe completion or failure. Each completed request creates its own history entry. Calls to existing ingestion endpoints do not implicitly request an evaluation.

Evaluate the dependency graph without recursive score or level calls. Detect cycles, fail upstream stability for products in them, and process other products after their upstream dependencies. If an upstream evaluation fails, use its last completed level for downstream evaluations. If no completed level exists, upstream stability is unknown and the downstream score and level are unavailable. Do not reject Input Port requests or grants because of this evaluation.

For an API-triggered evaluation, use the latest completed upstream levels; do not automatically evaluate upstream or downstream products. The next daily run evaluates all products in dependency order.

For levels, require at least one applicable gate at each level. If a level has none, stop at the highest verified lower level; if there is none, the level is unavailable. An unknown required check follows the ADR's unknown rule, not the inapplicable-gate rule.

Show the evaluation time, check outcomes and contributions, and history. Redact inaccessible checks, including their outcomes, contributions and evidence; aggregate values remain shared as decided in the ADR.

Cover weighted and partial results, missing and inapplicable evidence, unavailable scores and levels, request cohorts, cumulative level gates, cycles and dependent products, evaluation errors, concurrent daily and API triggers, authorization, configuration changes, history and restricted evidence.
