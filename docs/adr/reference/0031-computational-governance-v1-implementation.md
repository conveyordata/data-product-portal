# Built-in computational governance v1: implementation reference

This reference implements [Computational Governance](../0031-computational-governance-v1.md). The ADR defines the checks, scoring, levels and visibility policy; this document covers the backend flow and storage.

## Implementation shape

Use one assessment service and one background task, with ordinary functions rather than a check framework:

```text
Portal write -> mark affected products dirty in the same transaction
worker      -> load dependency graph and dirty products
            -> for each dirty product, upstream first:
                 load inputs once
                 calculate all checks, score and level
                 save results and acknowledge the refresh
```

Keep check keys, display metadata, weights and level requirements together in code. The calculation functions consume the loaded facts; they do not each fetch their own data. There is no plugin discovery, policy configuration, per-check scheduling or version selection.

`assessment_revision` is one integer constant copied into evaluations solely to mark rule changes in history. It is not needed to calculate or schedule anything. Keep it because the ADR requires those markers; increment it when the check set or calculation behavior changes, not for unrelated releases. Adding a check means changing the code, adding structured evidence fields only if needed, and marking all products dirty after deployment.

## Reading inputs

Load documentation, active Output Ports, approved Technical Asset links/configurations, schema properties, existing quality summaries, grants and completed upstream assessments. Reuse `InputPort.active_grants` semantics, including dates and revocation. Count distinct Consuming Data Products, excluding Explorations and self-consumption; keep self-dependencies for cycle detection.

Check readable rich-text content, not editor markup. Include nested schema properties. Configuration presence needs no platform call, and schema metadata needs no new ingestion mechanism.

### Reported quality

Reuse the existing latest-quality-summary selection (`created_at`, then ID, descending) for each active Output Port. Set `eligible_count` to the number with a summary and `observed_count` to the number whose latest `overall_status` is `success`. The fraction is `observed_count / eligible_count`; zero eligible ports makes the check inapplicable.

`warning`, `failure`, `error` and `unknown` reports count as not passing, not as evaluator errors. Preserve the actual reported status and time; do not infer test counts, apply freshness thresholds or execute quality tests. Access-request handling speed and its cohort calculations are not implemented in v1.

## Input invalidation

Record invalidation in the existing write transaction, not through outbound webhooks. Source updates that roll back must not leave refresh work.

| Changed input | Products to invalidate |
|---|---|
| Product creation or documentation | The Data Product |
| Output Port creation, status, deletion or owning product | Old and new owning products, and products consuming affected ports, as applicable |
| Data Product deletion | Surviving producers and consuming products affected by its removed relationships |
| Technical Asset status/configuration or link approval/removal | Products owning affected Output Ports |
| Schema ingestion or replacement | Product owning the Output Port |
| Quality-summary submission, overwrite or deletion | Product owning the Output Port |
| Grant approval, revocation, validity or Input Port removal | Producing product for consumption; consuming product for upstream stability |
| Upstream level or availability changes | Direct downstream products; propagate through affected descendants |
| Assessment changes, initial deployment or daily reconciliation | All Data Products |

Include schema ingestion and non-HTTP write paths. Capture affected IDs before deletion/reassignment. Port changes invalidate consuming products even if the producer's level is unchanged. For active dependency-graph changes, mark all products dirty rather than track incremental cycle membership.

Run one active worker across replicas, using a global database advisory lock held on its connection across per-product transactions. Process products sequentially, keep synchronous database work off the event loop, and stop if the lock connection is lost. No per-product worker pool or external job system is needed.

Capture the graph and requested refresh revisions together at batch start. Detect cycles once and process dirty products upstream first. Read each product's inputs consistently and acknowledge only its captured revision: later writes remain pending for the next batch. A failed product retains its last result and pending work; log the error and retry with backoff without blocking other assessments.

## Proposed data model

Use six small tables: one for pending work, two for results, and three for structured evidence. There are no executable definitions, JSON payloads or generic key/value records in the database.

```text
governance_refresh_state
  data_product_id PK/FK
  requested_revision, evaluated_revision
  requested_at, last_attempt_at

governance_evaluations
  id PK, data_product_id FK, input_revision
  evaluated_at, status, error
  score, level, level_name, level_state
  assessment_revision

governance_check_results
  evaluation_id FK, check_key                  -- composite PK
  area, display_name, weight
  required_level, required_level_name
  earned_fraction, evidence_reason
  observed_count, eligible_count, target_count

governance_quality_evidence
  evaluation_id, check_key, output_port_id     -- composite PK
  summary_id, reported_at, overall_status

governance_upstream_evidence
  evaluation_id, check_key, upstream_product_id -- composite PK
  source_evaluation_id, source_evaluated_at
  observed_level, observed_level_state, source_was_stale

governance_resource_evidence
  evaluation_id, check_key, resource_kind, resource_id, finding -- composite PK
```

Each evidence table has a cascading FK `(evaluation_id, check_key)` to the check result. Restrict the dedicated evidence tables to `reported_quality` and `upstream_stability` respectively. Use UUID identities, integer counters/counts, timezone-aware timestamps and numeric fractions/scores.

### Pending work versus assessment revision

`requested_revision` increments with each invalidation; `evaluated_revision` advances to the batch's captured value only when results are committed. A difference means pending work. These are work counters, unrelated to `assessment_revision`. They avoid losing edits made during evaluation without introducing a job lifecycle. `input_revision` records the acknowledged work counter on the evaluation and orders completed results.

### Results and evidence

* `status` distinguishes completed and failed attempts. Failed attempts publish no score, checks or evidence.
* `level_state` is `known` or `unknown` on completed assessments; unknown requires a null level. Known with a null level means no level was earned. Failed attempts have no level state.
* Presence/count checks use `observed_count` and `target_count`; coverage/rate checks use `observed_count` and `eligible_count`. For documentation, presence is 0 or 1.
* `earned_fraction` stores the result, not a duplicate pass/fail flag. `evidence_reason` distinguishes missing expected information, inapplicability, unknown input and dependency cycles. Unknown quantities stay null, not zero.
* Quality evidence stores one row per active Output Port with a report: the selected summary ID, its `created_at` as `reported_at`, and `overall_status`. Those snapshots justify the passing and eligible counts after a report is overwritten or replaced.
* Upstream evidence records one row per distinct upstream product and the assessment actually used, including its level state and age. Do not join to today's assessment to explain history.
* Resource evidence records typed references (`data_product`, `output_port`, `technical_asset`, `input_port`) and findings (`scope`, `contributor`, `unconfigured_resource`, `missing_schema`, `missing_type`, `missing_description`).

Capture all scoped Output Ports and relevant contributing resources, not just failures. Authorize quality-evidence Output Ports as well as general resource references. Upstream checks also need Input Port and Output Port references to authorize restricted relationships. Schema diagnostics need counts and affected Output Ports, not a copy of every property's text.

Publish each completed evaluation, its check/evidence rows and refresh acknowledgement in one transaction. Constrain fractions to 0-1, counts/weights to non-negative values, targets to valid positive values and results to one check key per evaluation. Validate evidence against the fraction; contradictions fail the assessment.

Allow only one completed evaluation per `(data_product_id, input_revision)` through a partial unique constraint, while permitting failed retries. Completed rows are immutable. Cascade deletion from the assessed product through its results/evidence, but never from referenced live resources: captured resource, summary and upstream IDs are historical observations, not live-resource FKs.

### Examples

IDs below are shortened for readability, and scores/fractions are rounded for display. Five is an illustrative reuse target, to validate during implementation/user feedback, not an agreed minimum. Three is the observed count in this example; active consumption needs only one product. Product-type-specific targets are outside v1.

Assume the other 11 checks pass and all 12 are applicable, including reported quality.

| Table | Stored values |
|---|---|
| `governance_evaluations` | `id = E1`, `data_product_id = D1`, `input_revision = 17`, `status = completed`, `assessment_revision = 1`, `score = 96.7`, `level = 3`, `level_state = known` |
| `governance_check_results` | `evaluation_id = E1`, `check_key = reuse_target`, `weight = 1`, `required_level = 4`, `observed_count = 3`, `target_count = 5`, `earned_fraction = 0.6` |
| `governance_resource_evidence` | `evaluation_id = E1`, `check_key = reuse_target`, `resource_kind = output_port`, `resource_id = OP1`, `finding = scope` |
| `governance_resource_evidence` | `evaluation_id = E1`, `check_key = reuse_target`, `resource_kind = data_product`, `resource_id = D2`, `finding = contributor` |
| `governance_resource_evidence` | `evaluation_id = E1`, `check_key = reuse_target`, `resource_kind = data_product`, `resource_id = D3`, `finding = contributor` |
| `governance_resource_evidence` | `evaluation_id = E1`, `check_key = reuse_target`, `resource_kind = data_product`, `resource_id = D4`, `finding = contributor` |

The fraction is `min(3 / 5, 1) = 0.6`. The score is `100 * (11 + 0.6) / 12 = 96.7%`; the partial reuse target prevents Adopted. Removing a consumer tomorrow does not change these rows. The next evaluation records the new count.

In a separate quality example, three active Output Ports have latest statuses `success`, `success` and `warning`; a fourth has no report. Store three quality-evidence rows and `observed_count = 2`, `eligible_count = 3`, `earned_fraction = 2 / 3`. The unreported port does not reduce this fraction. With no reports the check would be inapplicable, and no new integration is needed for the other checks.

## Dependencies and publication

Build the graph from active grants. Detect cycle members, including self-loops, and fail their upstream check with reason `dependency_cycle`. No active upstreams makes the check inapplicable.

For acyclic products, divide upstreams at Trusted or Adopted by the total number of upstream Data Products. If any upstream has no completed assessment or has `level_state = unknown`, return unknown instead. Use the last completed assessment after an upstream error, preserving its level state and showing its age.

| Upstream assessment | Effect on upstream stability |
|---|---|
| No completed assessment | Unknown |
| Completed, `level_state = unknown`, `level = null` | Unknown, including through further downstream products |
| Completed, `level_state = known`, `level = null` | Known failure to meet Trusted |
| Completed, `level_state = known`, level Registered or Discoverable | Known failure to meet Trusted |
| Completed, `level_state = known`, level Trusted or Adopted | Meets Trusted |

Invalidate direct downstream products in the publication transaction when `(level_state, level)` changes. Stop propagation when that pair stops changing. Never recursively call score calculations.

## Read API and UI

* `GET /v2/data_products/{id}/governance`: latest assessment and pending/stale state.
* `GET /v2/data_products/{id}/governance/history`: completed assessments for the selected time window.

Select the latest completed assessment by highest `input_revision`; show subsequent errors separately without exposing raw exceptions. Keep completed assessments for the product's lifetime, initially showing six months. Each completed refresh produces history; coalesced writes need not produce separate entries.

Use existing Data Product read authorization and reauthorize evidence through existing resource/Input Port visibility rules. Inaccessible or deleted resources redact the whole check, not the shared aggregate. Omit fractions, counts, contributions, resource IDs and links from its API response, and disable opening those check details in the UI. Apply the same rule to history and cross-product filters; hiding UI details alone is insufficient. Aggregate-inference prevention is outside v1. Show age, errors and revision markers as specified by the ADR; no settings or refresh API is needed.

## Validation

* Check calculations and edge cases: empty rich text/schema, nested properties, active grants and distinct consumers; one consumer passing active consumption versus the separate reuse target.
* Quality reports: none, partial port coverage, every supported status, latest-report selection, overwritten reports and immutable quality evidence.
* Partial scores versus cumulative levels; known/no-level versus unknown; multi-hop unknown propagation and cycles.
* All relevant write paths, including schema replacement, deletion and non-HTTP writes; changes during a batch; rollback; retries and worker restart/lock loss.
* Immutable history and evidence, resource deletion, revision markers and current/historical/filter authorization.
* Existing sample products and a product with no setup: useful corrective actions, not an empty scorecard.
