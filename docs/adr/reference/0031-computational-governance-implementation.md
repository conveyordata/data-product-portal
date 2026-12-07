# Computational governance implementation reference

This reference accompanies [ADR-0031](../0031-computational-governance.md). The schema is a proposal; the ADR's open questions remain unresolved.

## Defining a check

Implement checks in Portal code, rather than storing executable rules in the database. A check definition supplies:

* A stable key, definition version and pillar.
* An evaluator that reads the necessary evidence and returns an earned fraction when defined, evidence for the explanation and, where needed, a reason why evidence is missing, inapplicable or unknown.
* The conditions for a full pass and for partial credit, and which evidence is expected or inapplicable.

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

The daily task uses the registry in its own Portal code:

1. Run the registered evaluators using the configured weights and fixed level gates.
2. Store the results and the check versions, weights and gates used together in the evaluation snapshot. Changing only a weight does not require a new check version.

The database stores results, not executable checks. No separate check deployment or policy-activation step is needed. During a rolling Portal deployment, an evaluation may run on either release; it records the actual check versions and weights it used. Daily jobs must still be coordinated across replicas to avoid duplicate publications. Old completed results remain readable without keeping old evaluator code runnable.

Admins can configure weights, but cannot customize check definitions, thresholds or level gates in the first version. If these become configurable later, their values and scope must be captured in evaluation snapshots. Custom evaluators would also need a decision on execution, authorization and security; the current code registry does not provide that capability.

A pillar groups related checks for presentation, such as discoverability or product lifecycle and maintenance. It does not have a separate weight or affect the score calculation.

The first version uses Portal data for discoverability, interoperability, reliability and consumption checks. The intended initial set includes descriptions and About, Technical Asset configuration, Output Port schemas, quality results, upstream stability, request handling speed, consumption and orphaning. Configuration does not prove that the underlying resource exists or contains data; quality checks use Portal summaries rather than individual test counts.

The initial levels follow the lean design: Registered requires description and configured Technical Assets; Discoverable adds About and schema; Trusted adds quality and upstream stability; Adopted adds active consumers and at least five Consuming Data Products. Request handling speed contributes to the score, not a level gate.

### Request handling speed

At evaluation time, include Input Port requests made in the last 30 days that are at least 24 hours old, plus older requests that are still pending. Requests less than 24 hours old are excluded. For the included requests:

* Approval or rejection within 24 hours passes; a later decision or an overdue pending request fails.
* Cancellation within 24 hours is excluded; a later cancellation in the 30-day cohort fails.
* An older overdue pending request leaves the metric once resolved or cancelled. This allows its contribution to disappear immediately rather than recording its late outcome.
* Expiry or revocation of a grant does not change the original request's handling result.

Compare the percentage passing with a 90% target. The conversion to partial credit remains to be defined; an empty cohort is inapplicable.

## Proposed database schema

Use one `governance_evaluations` table:

| Field | Purpose |
|---|---|
| `id`, `data_product_id` | Primary key and foreign key to the Data Product. |
| `evaluation_slot`, `evaluated_at` | Scheduled run and actual evaluation time. Index by Data Product and slot for current results and history. |
| `status`, `error` | Evaluation attempt status; failed attempts report an error and do not replace the last completed result. |
| `snapshot` | JSONB containing the score, level, check results, evidence, check versions, weights and level gates used. Null for a failed attempt. |

An evaluation snapshot is immutable once completed. Publish it atomically; use a database constraint to allow at most one completed evaluation per Data Product and scheduled slot, while permitting failed attempts and retries. Coordinate daily jobs across replicas to avoid duplicate work. Read the latest completed evaluation by slot, not by the time an older job finishes; show failures separately. Retention and deletion behaviour remain open.

Validate that check keys are unique within a snapshot, weights are non-negative with a positive total, and level gates refer to defined levels. Validate these in application code because the check data is stored in JSONB.

Derive fail, partial and pass from an earned fraction of `0`, between `0` and `1`, and `1`, respectively; do not store a separate outcome. Constrain defined fractions to the range 0–1. Record missing expected evidence with a fraction of `0`; record inapplicable or unknown evidence with a null fraction and a reason distinguishing the two. Evaluation status remains separate and records whether the whole evaluation completed or failed. A completed evaluation may have an unavailable score or level; represent these as null rather than zero.

Evidence must support the fraction. A known absence of expected evidence is a failed check; contradictory evidence or evidence insufficient to justify the claimed fraction is an evaluation error and cannot produce a published result.

Evidence and check details need enough resource references to enforce visibility when read. Do not rely on a stored display name or a previously authorized snapshot to grant access; if a resource needed to authorize a check can no longer be authorized, redact that check. The exact check-visibility rules remain open.

### Example JSON snapshot

This excerpt shows an illustrative consumption check with a target of five. IDs are shortened. Other checks, their level gates and level definitions are omitted; assume their weights total 90 and they pass.

```json
{
  "format_version": 1,
  "score": 96,
  "level": 3,
  "checks": [
    {
      "key": "consumption",
      "version": 1,
      "pillar": "product lifecycle and maintenance",
      "weight": 10,
      "required_level": 4,
      "earned_fraction": 0.6,
      "evidence": {
        "count": 3,
        "target": 5,
        "resource_refs": [
          {"type": "output_port", "id": "op1"},
          {"type": "data_product", "id": "dp1"},
          {"type": "data_product", "id": "dp2"},
          {"type": "data_product", "id": "dp3"}
        ]
      }
    }
  ]
}
```

With `min(count / 5, 1)`, three Consuming Data Products earn `0.6`. The check contributes 6 points; the omitted checks contribute 90. The score is 96, but the partial check does not pass the level-4 gate. The counting and partial-credit rules are illustrative and remain to be decided.

The full snapshot records every check, its display information, evidence and any missing, inapplicable or unknown reason, as well as the level definitions used. A null score or level means unavailable, not zero. Check versions and weights in successive snapshots identify rule changes; `format_version` identifies the JSON shape, not a check version.

### Cross-product queries

The scorecard and history read complete snapshots for one Data Product. A query such as “find Data Products with a failing consumption check” must select the latest completed evaluation per visible Data Product and inspect its JSON checks. PostgreSQL supports JSONB queries and indexes, but these queries and their indexes are less straightforward than with one relational row per check. Apply visibility and check redaction when filtering as well as when displaying results, so a filter cannot expose restricted check details. If cross-product reporting becomes important, add suitable indexes or normalize check results in a future migration.

## Adding or changing a check

1. Add or change the evaluator in Portal code and register its new version, weight and any level gate.
2. Evaluate it for current Data Products in the next daily run. Persist its result alongside the other results and calculate the score and level under the current rules.
3. Keep completed evaluation snapshots unchanged. They show what was reported under the rules in effect at the time.

Historical recalculation and backfilling are deferred to v2. They may require historical evidence, upstream results and dependency relationships that were not captured; current state cannot substitute for them.

## Evaluation and validation

Evaluate the dependency graph without recursive score or level calls. Detect cycles, fail upstream stability for products in them, and process other products after their upstream dependencies. If an upstream evaluation fails, use its last completed level for downstream evaluations. If no completed level exists, upstream stability is unknown and the downstream score and level are unavailable. Do not reject Input Port requests or grants because of this evaluation.

Show the evaluation time, check outcomes and contributions, and history. Redact inaccessible checks, including their outcomes, contributions and evidence; aggregate values remain shared as decided in the ADR.

Cover weighted and partial results, missing and inapplicable evidence, unavailable scores and levels, request cohorts, cumulative level gates, cycles and dependent products, evaluation errors, configuration changes, history and restricted evidence.
