# Computational governance implementation reference

This reference accompanies [ADR-0031](../0031-computational-governance.md). The schema is a proposal; the ADR's open questions remain unresolved.

## Defining a check

Implement checks in Portal code, rather than storing executable rules in the database. A check definition supplies:

* A stable key, definition version and pillar.
* An evaluator that reads the necessary evidence and returns an outcome, an earned fraction when defined, and evidence for the explanation.
* The conditions for a full pass and for partial credit. Missing and inapplicable evidence remain subject to the open policy.

Give a check a new version when its meaning, evidence or scoring changes. Register it with the score weight and, if applicable, the earliest level it gates. The implementation and its persisted definition must agree; changing a weight alone does not require a new check version.

The first version uses Portal data for discoverability, interoperability, reliability and consumption checks. The intended initial set includes descriptions and About, Technical Asset configuration, Output Port schemas, quality results, upstream stability, request handling speed, consumption and orphaning. Configuration does not prove that the underlying resource exists or contains data; quality checks use Portal summaries rather than individual test counts.

The initial levels follow the lean design: Registered requires description and configured Technical Assets; Discoverable adds About and schema; Trusted adds quality and upstream stability; Adopted adds active consumers and at least five Consuming Data Products. Request handling speed contributes to the score, not a level gate. Its intended measure is the percentage of approved or rejected Input Port requests handled within 24 hours among those handled in the preceding 30 days, against a 90% target.

## Proposed database schema

| Table | Proposed fields and constraints | Purpose |
|---|---|---|
| `governance_check_versions` | `(check_key, version)` primary key; pillar, display name, description | Immutable snapshot of each code-defined check version. |
| `governance_policy_versions` | `id` primary key; `created_at`; level definitions | Immutable snapshot of the portal-wide policy, including level names and ordering. |
| `governance_policy_checks` | `(policy_id, check_key)` primary key; check version, weight, earliest required level or null; foreign keys to policy and check version | Records the check versions, weights and level gates in a policy. Validate non-negative weights, a positive total weight and valid level references before publishing a policy. |
| `governance_evaluations` | `id` primary key; `data_product_id`, `policy_id`, kind, evaluation time, recorded time, status, error, score and level; optional source evaluation; unique `(id, policy_id)` | Records an evaluation attempt and, when completed, the score and level calculated with its policy. Kind distinguishes daily observations from historical backfills. Failed attempts have no published score or level. |
| `governance_check_results` | `(evaluation_id, check_key)` primary key; `policy_id`, outcome, earned fraction, evidence; foreign keys `(evaluation_id, policy_id)` to the evaluation and `(policy_id, check_key)` to the policy check | Records the result used by both projections. The composite foreign keys prevent a result from referring to a check outside the evaluation's policy. |

Use string statuses and nullable earned fractions for outcomes whose contribution is not defined. Constrain defined fractions to the range 0–1. Evidence can be structured JSON, but each resource-specific item must identify its resource and visibility scope so it can be redacted at read time. Do not rely on a stored display name or a previously authorized snapshot to grant access; if the resource can no longer be authorized, do not expose its evidence.

Run checks in a separate daily background task and publish a completed evaluation and its results atomically. Failed attempts report an error without replacing the last completed result. Coordinate daily runs across replicas and enforce the chosen uniqueness and retry rules in the database; a historical backfill must not replace a daily observation. Retention and deletion behaviour remain open.

## Adding a check and recalculating history

1. Add the evaluator and a versioned definition. Add its weight and any level gate to a new policy version.
2. Evaluate it for current Data Products in the next daily run. Persist its result alongside the other results and calculate the score and level under the new policy.
3. Keep existing evaluations and their policy references unchanged. They explain what was actually reported under the old rules.
4. If recalculation is chosen, derive a comparable historical score from stored results and the selected policy only when the necessary compatible results exist. A weight-only change can use the stored earned fractions. A changed check definition may require historical evidence that was not stored; old fractions do not automatically represent the new definition.
5. A newly added check has no result in older evaluations. Backfill it only if its inputs can be reconstructed for each historical evaluation time; never use current state as if it were historical evidence. A persisted backfill is a separate evaluation under the new policy, linked to the source evaluation and labelled with both its historical evaluation time and its actual recording time. Otherwise mark the recalculated point incomplete or unavailable. Whether to display an incomplete score, exclude the check or show only the original score is an open policy decision.

Recalculating levels has the same limitation and may also require historical upstream results and dependency relationships under the selected policy. Evaluate those dependencies consistently for the historical time; otherwise the recalculated level is unavailable. Preserve original scores and levels even if a recalculated view is later added.

## Evaluation and validation

Evaluate the dependency graph without recursive score or level calls. Detect cycles, fail upstream stability for products in them, and process other products after their upstream dependencies. If an upstream evaluation fails, use its last completed level for downstream evaluations; the case where no completed level exists remains open. Do not reject Input Port requests or grants because of this evaluation.

Show the evaluation time, check outcomes and contributions, and history. Redact inaccessible checks, including their outcomes, contributions and evidence; aggregate values remain shared as decided in the ADR.

Cover weighted and partial results, cumulative level gates, cycles and dependent products, evaluation errors, configuration changes, history and restricted evidence. Add cases for missing and inapplicable evidence after their policy is decided.
