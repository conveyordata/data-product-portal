# Built-in computational governance v1: implementation reference

This reference implements [Computational Governance](../0033-computational-governance-v1.md). The ADR defines the checks, scoring, levels and visibility policy; this document covers the backend flow and storage.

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

Keep check keys, display metadata, weights and level requirements together in code. The calculation functions consume the loaded facts; they do not each fetch their own data. There is no plugin discovery, policy configuration, per-check scheduling or runtime policy selection.

One integer constant identifies the current `assessment_revision`; only the current evaluator runs. Retain immutable descriptions for older revisions, including display metadata, weights, level requirements and level names, and the typed evidence readers needed to explain their results. Select these by the stored revision and check key, never by today's definitions. The revision is not a scheduling counter or selectable policy.

Adding a check means adding its calculation, typed evidence model and assessment description, incrementing the revision, and marking all products dirty after deployment. No evidence-table migration or policy-activation step is needed.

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

Use three tables: one for pending work, one for evaluations and one for check results. Evidence is typed JSONB on each result; executable checks and assessment definitions stay in code.

```text
governance_refresh_state
  data_product_id PK/FK
  requested_revision, evaluated_revision
  requested_at, last_attempt_at

governance_evaluations
  id PK, data_product_id FK, input_revision
  evaluated_at, status, error
  score, level, level_state
  assessment_revision

governance_check_results
  evaluation_id FK, check_key -- composite PK
  earned_fraction, reason, observed_at
  evidence JSONB
```

Use UUID identities, integer work counters, timezone-aware timestamps and numeric fractions/scores. Check results cascade from their evaluation; their check keys and evidence models are validated in code against the assessment revision.

### Pending work versus assessment revision

`requested_revision` increments with each invalidation; `evaluated_revision` advances to the batch's captured value only when results are committed. A difference means pending work. These are work counters, unrelated to `assessment_revision`. They avoid losing edits made during evaluation without introducing a job lifecycle. `input_revision` records the acknowledged work counter on the evaluation and orders completed results.

### Results and evidence

* `status` distinguishes completed and failed attempts. Failed attempts publish no score, checks or evidence.
* `level_state` is `known` or `unknown` on completed assessments; unknown requires a null level. Known with a null level means no level was earned. Failed attempts have no level state.
* `earned_fraction` stores the result, not a duplicate pass/fail flag. A null fraction requires a `reason` distinguishing inapplicable from unknown; missing expected information instead earns zero. Reasons also identify dependency cycles.
* `observed_at` records when the evaluator read the inputs. V1 freshness uses pending work counters, not a per-check expiry rule. A quality report's own timestamp remains in its evidence; rereading an old report does not make the report newer. External freshness policies are outside v1.
* Evidence snapshots the facts actually used, not today's related objects or a copy of every schema property's text.

Validate evidence with Pydantic models selected by `(assessment_revision, check_key)`, reusing models when their shape and meaning are unchanged:

| Evidence shape | Check-specific fields |
|---|---|
| Presence/target | `observed_count`, `target_count`; documentation presence is 0 or 1 |
| Coverage | `observed_count`, `eligible_count` |
| Reported quality | Coverage counts and `reports`: each selected `output_port_id`, `summary_id`, `reported_at` (summary `created_at`) and `overall_status` |
| Upstream stability | Coverage counts and `upstreams`: each `upstream_product_id`, nullable `source_evaluation_id`/`source_evaluated_at`, `observed_level`, `observed_level_state` and `source_was_stale` |

These are models for the initial checks, not a requirement that every future check use counts. Unknown quantities stay null, not zero. Preserve quality-report and upstream observations even if their source rows are overwritten or removed. Existing quality-summary `dimensions` is already JSONB with a typed API schema; governance additionally needs result/evidence consistency validation.

Every model has a common `references` list using one shared model with `kind`, `id` and `finding`. Kinds are `data_product`, `output_port`, `technical_asset` and `input_port`; findings include `scope`, `contributor`, `unconfigured_resource`, `missing_schema`, `missing_type` and `missing_description`. Capture all scoped Output Ports and contributing resources, including Input Ports and Output Ports that authorize restricted relationships. Quality-report Output Ports also belong here. Check-specific IDs must be covered by the appropriate authorizable references; redaction reads only this common list.

Publish each completed evaluation, its check results and refresh acknowledgement in one transaction. SQL constrains fractions to 0-1 and enforces one check key per evaluation. Typed model validation constrains counts to non-negative values, targets to positive values, and checks consistency between evidence, references, reason and fraction. Contradictions fail the assessment rather than publishing a plausible score.

Allow only one completed evaluation per `(data_product_id, input_revision)` through a partial unique constraint, while permitting failed retries. Completed rows are immutable. Cascade deletion from the assessed product through its evaluations and check results, but never from referenced live resources: captured resource, summary and upstream IDs are historical observations, not live-resource FKs.

### Examples

IDs below are shortened for readability, and scores/fractions are rounded for display. Five is an illustrative reuse target, to validate during implementation/user feedback, not an agreed minimum. Three is the observed count in this example; active consumption needs only one product. Product-type-specific targets are outside v1.

Assume the other 11 checks pass and all 12 are applicable, including reported quality.

| Table | Stored values |
|---|---|
| `governance_evaluations` | `id = E1`, `data_product_id = D1`, `input_revision = 17`, `status = completed`, `assessment_revision = 1`, `score = 96.7`, `level = 3`, `level_state = known` |
| `governance_check_results` | `evaluation_id = E1`, `check_key = reuse_target`, `earned_fraction = 0.6`, `reason = null`, `observed_at = 2026-12-09T08:00:00Z`, `evidence` below |

Revision 1's code description supplies weight 1 and required level 4 (Adopted). The evidence captures the target actually used and three distinct consumers through Input Ports IP2, IP3 and IP4:

```json
{
  "observed_count": 3,
  "target_count": 5,
  "references": [
    {"kind": "output_port", "id": "OP1", "finding": "scope"},
    {"kind": "data_product", "id": "D2", "finding": "contributor"},
    {"kind": "data_product", "id": "D3", "finding": "contributor"},
    {"kind": "data_product", "id": "D4", "finding": "contributor"},
    {"kind": "input_port", "id": "IP2", "finding": "contributor"},
    {"kind": "input_port", "id": "IP3", "finding": "contributor"},
    {"kind": "input_port", "id": "IP4", "finding": "contributor"}
  ]
}
```

The fraction is `min(3 / 5, 1) = 0.6`. The score is `100 * (11 + 0.6) / 12 = 96.7%`; the partial reuse target prevents Adopted. Removing a consumer tomorrow does not change these rows. The next evaluation records the new count.

In a separate quality example, three active Output Ports have latest statuses `success`, `success` and `warning`; a fourth has no report. Store one `reported_quality` result with `earned_fraction = 2 / 3`. Its evidence contains `observed_count = 2`, `eligible_count = 3`, three report snapshots in `reports`, and all four scoped Output Ports in `references`. The unreported port does not reduce this fraction. With no reports, use a null fraction and reason `inapplicable`; no new integration is needed for the other checks.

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

Use existing Data Product read authorization and reauthorize each check's common `references` through existing resource/Input Port visibility rules before serializing evidence. Inaccessible or deleted resources redact the whole check, not the shared aggregate. Omit fractions, counts, contributions, resource IDs and links from its API response, and disable opening those check details in the UI. Apply the same rule to history and any cross-product filters; hiding UI details alone is insufficient. V1 reads evidence one evaluation at a time and needs no separate SQL resource-reference table. Aggregate-inference prevention is outside v1. Show age, errors and revision markers as specified by the ADR; no settings or refresh API is needed.

## Validation

* Check calculations and edge cases: empty rich text/schema, nested properties, active grants and distinct consumers; one consumer passing active consumption versus the separate reuse target.
* Quality reports: none, partial port coverage, every supported status, latest-report selection, overwritten reports and immutable quality evidence.
* Partial scores versus cumulative levels; known/no-level versus unknown; multi-hop unknown propagation and cycles.
* All relevant write paths, including schema replacement, deletion and non-HTTP writes; changes during a batch; rollback; retries and worker restart/lock loss.
* Typed evidence validation, contradictory fractions, complete shared references and current/historical/filter authorization, including deleted resources.
* Immutable history, report replacement and old revision metadata/evidence readers after checks change or are removed.
* Existing sample products and a product with no setup: useful corrective actions, not an empty scorecard.
