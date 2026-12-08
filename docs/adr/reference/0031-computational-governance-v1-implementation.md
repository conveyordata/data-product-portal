# Built-in computational governance v1: implementation reference

This reference describes the implementation of [Computational Governance](../0031-computational-governance-v1.md): built-in checks based on Portal information, scoring, maturity levels and history.

## Existing inputs

| Input | Existing source | V1 use |
|---|---|---|
| Product documentation | `DataProduct` and `AbstractDataProduct`: description, About, usage | Three documentation checks |
| Output Ports | `OutputPort`: owning product and status | Published-port check and applicability |
| Resource links | `TechnicalAssetOutputPortAssociation`, `TechnicalAsset`: approval, status, configuration | Configured resources per Output Port |
| Schema | `OutputPortSchemaObject`, `OutputPortSchemaProperty` | Presence, types and descriptions |
| Requests | `InputPortRequest`: requested time, decided time and decision | Request handling |
| Relationships and grants | `InputPort.active_grants` over `InputPortRequest` rows | Upstream graph and active consumption |
| Assessment results | New persisted evaluations | Upstream Trusted requirement and history |

Reuse the existing grant-validity rules rather than approximating consumption with Input Port status. Require an active Output Port for consumption and upstream edges. Exclude self-consumption from the consumer count, but keep a self-dependency as a cycle. Approved links to archived or unconfigured Technical Assets do not satisfy configured resources. A configuration record is sufficient; do not contact the underlying platform.

For rich text, check readable content rather than the presence of editor markup. For schema presence, each included Output Port needs at least one object containing a property. Type and description fractions count all stored properties of active Output Ports, including nested properties; their separate presence gate prevents a product from passing Discoverable when one of its Output Ports has no schema.

## Code-owned assessment

Use ordinary backend functions and one fixed list of definitions. A definition contains a stable key, area, display name, weight 1 and optional required level. There is no per-check version, database definition table, runtime plugin discovery or deployment configuration.

Record one assessment revision as `ruleset_version` on each evaluation. Increment it for added/removed checks, changed calculation semantics, thresholds, weights or level requirements, and behavior-changing fixes, including changes introduced through shared helpers. Cosmetic changes and unrelated Portal releases do not require a new revision. There is no version selection, policy activation or need to retain runnable old evaluators.

For example, `reuse_target` computes `min(count / 5, 1)` and records its count, target and contributing resource references. Changing the target to ten increments the assessment revision, not a check-specific version. Earlier evaluations retain target 5 and their original result. Changing which products count also increments the revision, even if the numeric target stays the same. Tests and review must ensure behavior-changing edits update the assessment revision.

Persist `earned_fraction` and an optional reason distinguishing missing evidence, inapplicability and unknown input. Pass, partial and fail derive from fractions 1, between 0 and 1, and 0; do not store a second outcome. Inapplicable and unknown results have null fractions. An unknown required check makes score and level unavailable; an unknown positively weighted non-gate check makes only the score unavailable. No positively weighted applicable checks means unavailable, not zero.

The evidence must justify the fraction. Missing expected evidence produces fraction 0 with a reason; contradictory evidence or an unsupported claimed fraction fails the evaluation. A completed evaluation may have a null score or level because a check is unknown; that is distinct from an evaluation error.

### Adding or changing a check

1. Add or change the evaluator, its stable key, weight and level requirement in the built-in definitions, and increment the assessment revision. Reuse an existing evidence shape or add explicit columns/a dedicated table when the new facts require one. Include behavior changes introduced through shared helpers.
2. Invalidate all products after deployment. Their next assessment evaluates the complete check set against current Portal information, then derives score and level from those shared results.
3. Keep completed evaluations unchanged and mark the rule change in history. Current state cannot be used to manufacture results for past evaluations.

### Request handling

At evaluation time `T`, select requests for active Output Ports of the producing product, deduplicated by request ID:

1. Requests arriving in `(T - 30 days, T - 24 hours]`.
2. Older requests still pending at `T`.
3. Older requests decided or cancelled late in `(T - 30 days, T]`.

Exclude timely cancellations and all arrivals younger than 24 hours. An approval or rejection within 24 hours earns a successful handling result; late decisions, late cancellations and overdue pending requests fail. Compute `min(successful / eligible / 0.9, 1)`. An empty set is inapplicable.

A request arriving 45 days ago remains a failure while pending. Resolving it late today keeps it in the denominator for another 30 days; it then ages out. Revoking or expiring an approved grant does not remove its request from this calculation. A settled request without a valid decision timestamp is an evaluation error, not a silently excluded request.

## Input invalidation

Invalidation is an internal consequence of existing writes, not a public event subscription or trigger API.

| Changed input | Products to invalidate |
|---|---|
| Description, About or usage | The Data Product |
| Output Port creation, status, deletion or owning product | Old and new owning products, and products consuming affected ports, as applicable |
| Data Product deletion | Surviving producers and consuming products affected by its removed relationships |
| Technical Asset status/configuration or link approval/removal | Products owning affected Output Ports |
| Schema ingestion or replacement | Product owning the Output Port |
| Input Port request creation, decision or cancellation | Producing product for request handling |
| Grant approval, revocation, validity or Input Port removal | Producing product for consumption; consuming product for upstream stability |
| Upstream level or availability changes | Direct downstream products; propagate through affected descendants |
| Check definitions or scoring policy in a release | All Data Products |
| Clock advances, daily reconciliation | All Data Products, including those without writes |

Metadata-only edits cannot be assumed to emit all required events today. In particular, schema ingestion replaces schema rows directly, and request changes have their own write paths. Add invalidation to the relevant service transactions; do not rely solely on existing outbound webhooks. Capture old relationship IDs before deletion or reassignment.

Port and relationship changes invalidate consuming products even if the producing product's level stays unchanged. When the active dependency graph changes, conservatively invalidate all Data Products: cycle membership can change beyond the directly edited relationship. V1 accepts this extra work instead of implementing incremental cycle tracking.

V1 can reevaluate all built-in checks for each affected product rather than maintain a fine-grained execution graph per check. The dependency table determines which products are dirty. This trades a small amount of repeated local computation for fewer invalidation paths and no generic rules engine.

## Background evaluation

Run one active governance worker across Portal replicas, protected by one global database advisory lock. Process dirty products sequentially, upstream first. There are no concurrent per-product workers or per-product advisory locks in v1. This follows the existing background-task approach, favoring simpler coordination over throughput.

Hold the global lock on the worker's dedicated database connection for the batch and use that connection for the sequential per-product transactions. Release the lock on exit and stop processing if the connection is lost. Individual products publish in separate transactions, so one failed assessment does not roll back the batch. Keep synchronous database work off the application's event loop.

Capture the dependency graph and dirty products' requested revisions in one consistent snapshot at the start of the batch. Detect cycles once for that graph, then evaluate the dirty products in dependency order. Read each product's inputs in a consistent snapshot and acknowledge only its captured revision. Writes or topology changes arriving during the batch remain pending, even if an input read already includes them; rebuild the graph for the next batch rather than trying to repair a running execution plan.

## Proposed data model

Store results and all v1 evidence in explicit columns and related rows. Reuse count fields where their meaning is shared; use dedicated evidence tables for request handling and upstream observations. There is no JSON evidence column or arbitrary key/value table.

### `governance_refresh_state`

One row per Data Product, deleted with it.

This is durable work bookkeeping, not check or policy versioning. An equivalent queue could replace it, but v1 keeps pending work separate from immutable evaluation history rather than adding queued/running states and recovery to evaluation records. The counters ensure a write arriving during evaluation still requires another run; an in-memory flag or an unconditionally cleared dirty flag cannot provide that guarantee.

| Column | Purpose |
|---|---|
| `data_product_id` | Primary key and cascading Data Product FK |
| `requested_revision`, `evaluated_revision` | Monotonic counters; unequal means pending work |
| `requested_at`, `last_attempt_at` | Refresh scheduling and operational visibility |

Increment `requested_revision` in the same transaction as the input change. Daily reconciliation also increments it to schedule time-based work. The single worker advances `evaluated_revision` to the captured revision atomically with successful publication. A newer invalidation remains pending and the published result is marked stale until it is processed. Failed attempts leave the revision pending; retry with backoff and log errors explicitly.

### `governance_evaluations`

| Column | Purpose |
|---|---|
| `id`, `data_product_id` | Primary key and cascading Data Product FK |
| `input_revision` | Captured refresh revision; also orders completed evaluations for the product |
| `trigger` | Internal invalidation or daily reconciliation |
| `evaluated_at`, `status`, `error` | Evaluation time and completed/failed attempt information |
| `score`, `level`, `level_name` | Nullable aggregate result; failed attempts publish neither |
| `level_state` | `known` or `unknown` for completed evaluations; null for failed attempts |
| `ruleset_version` | Single assessment revision identifying the complete built-in check set and its semantics |

### `governance_check_results`

| Column | Purpose |
|---|---|
| `evaluation_id`, `check_key` | Composite primary key; cascading evaluation FK |
| `area`, `display_name` | Presentation metadata used |
| `weight`, `required_level`, `required_level_name` | Fixed v1 policy, copied into history |
| `earned_fraction`, `evidence_reason` | Result, or reason it is missing, inapplicable or unknown |
| `observed_count` | Observed quantity, such as typed properties, timely requests or active Consuming Data Products |
| `eligible_count` | Denominator for coverage/rate checks; null for a simple presence or count target |
| `target_count` | Required count for presence/target checks; null for coverage/rate checks |

The count fields have fixed meanings, not arbitrary metric names:

| Checks | `observed_count` | `eligible_count` | `target_count` |
|---|---|---|---|
| Description, About, usage instructions | 1 if readable content is present, otherwise 0 | null | 1 |
| Published Output Port | Number of active Output Ports | null | 1 |
| Configured resources | Number of active Output Ports with a qualifying Technical Asset link | Number of active Output Ports | null |
| Schema present | Number of active Output Ports with a non-empty schema | Number of active Output Ports | null |
| Property types/descriptions | Number of properties meeting the requirement | Number of stored properties of active Output Ports | null |
| Request handling | Number of timely approvals/rejections | Number of eligible requests | null |
| Upstream stability | Number of upstreams known to be Trusted or Adopted | Number of distinct active upstream Data Products | null |
| Active consumption | Number of distinct active Consuming Data Products | null | 1 |
| Reuse target | Number of distinct active Consuming Data Products | null | 5 |

Counts do not replace applicability, unknown or cycle rules. For example, zero stored properties with active Output Ports gives a failed property-type check, not an undefined division; a cycle fails upstream stability even if earlier upstream levels were Trusted. Use `evidence_reason` to explain these cases. Record known counts even for inapplicable or unknown results; do not turn an unknown quantity into zero.

### `governance_request_handling_evidence`

One row for the request-handling check, including when its cohort is empty.

| Column | Purpose |
|---|---|
| `evaluation_id`, `check_key` | Composite primary key and FK to the check result; restrict the key to `request_handling` |
| `arrival_window_start`, `arrival_window_end` | Actual arrival-cohort boundaries, `T - 30 days` and `T - 24 hours` |
| `response_target_seconds`, `on_time_target_fraction` | Actual thresholds used: 86400 and 0.9 |
| `overdue_pending_count` | Eligible requests still pending beyond the response target |
| `late_decision_count`, `late_cancellation_count` | Eligible requests handled late, including retained older requests |

The parent check's `observed_count` is the timely count; its `eligible_count` must equal that count plus the three failure counts. The arrival-window start also bounds late resolutions retained from older requests. The parent evaluation supplies `T`. These snapshot fields explain the rate and recovery window without copying complete request records.

### `governance_upstream_evidence`

One row per distinct upstream Data Product, not per grant or Input Port.

| Column | Purpose |
|---|---|
| `evaluation_id`, `check_key`, `upstream_product_id` | Composite primary key; the first two reference the check result, restricted to `upstream_stability` |
| `source_evaluation_id`, `source_evaluated_at` | Identity and time of the completed upstream assessment actually used; null if none exists |
| `observed_level` | Nullable level observed in that assessment; do not join to today's level to explain history |
| `observed_level_state` | Captured `known` or `unknown`; unknown if no completed source assessment exists |
| `source_was_stale` | Whether the upstream result was already stale when used |

A completed source assessment can have a known result with no earned level, or an unknown level because its own required evidence is unknown. Snapshot `observed_level_state` as well as `observed_level`; source evaluation existence alone cannot distinguish them. Store cycle membership on the check through the `dependency_cycle` evidence reason, rather than trying to justify it from previous levels. Upstream product and source evaluation IDs are historical references, not cascading FKs to live resources.

### `governance_resource_evidence`

Relational references for checks' scope, contributors and affected resources. Upstream product and assessment observations already live in `governance_upstream_evidence`; include both tables when authorizing a check.

| Column | Purpose |
|---|---|
| `evaluation_id`, `check_key` | Composite cascading FK to the check result |
| `resource_kind` | Fixed enum: `data_product`, `output_port`, `technical_asset` or `input_port` |
| `resource_id` | UUID of the referenced resource |
| `finding` | Fixed enum: `scope`, `contributor`, `unconfigured_resource`, `missing_schema`, `missing_type` or `missing_description` |

Use `(evaluation_id, check_key, resource_kind, resource_id, finding)` as the primary key. This structured reference avoids both arbitrary key/value evidence and separate nullable columns for each resource kind. References are captured IDs, not FKs that delete historical rows when a resource disappears. Dispatch to the existing visibility rules for each resource kind on read; a missing resource redacts the whole check without deleting its stored facts.

Record all scoped active Output Ports, not just failures. Add contributing Technical Assets for configured resources and distinct Consuming Data Products for reuse. For upstream stability, record the Input Ports and upstream Output Ports establishing the relationships; seeing an upstream product alone does not grant access to a restricted relationship. Apply existing Input Port visibility as well as resource visibility.

For schema checks, record affected Output Ports with the corresponding finding; v1 stores aggregate property counts and links to the affected ports, not a copy of every schema property or its text. Product documentation checks need no extra reference beyond their owning Data Product.

### Integrity and history

Constrain non-negative weights and counts, fractions in 0-1, valid levels and unique evaluation/check pairs. Require positive count targets and response durations, a request target fraction greater than 0 and at most 1, and ordered cohort boundaries. When both counts are known, an observed coverage/rate count cannot exceed its eligible count. Validate the required evidence shape for each check, request count totals, and upstream counts against the captured upstream rows. Publish a completed evaluation, its checks and all evidence atomically. Failed attempts retain an error but no published check or evidence rows.

Validate the built-in policy's positive total weight and valid level requirements before evaluation. A product-specific empty applicable denominator still yields a null score. Keep failed attempts observable separately from the latest completed result. Read the latest completed result by highest `input_revision`, not completion timestamp. Keep history for the product's lifetime and show the latest six months initially.

Use UUIDs for identities, big integers for revisions and counts, timezone-aware timestamps, numeric columns for scores/fractions/weights, small integers for ordered levels, and text or enums for keys, names, reasons and statuses. A partial unique constraint on `(data_product_id, input_revision)` for completed evaluations permits failed retries but only one completed result per revision. Skip revisions already acknowledged. Evidence rows are immutable with their completed evaluation and cascade only from that evaluation/check, not from referenced live resources. Deleting the assessed Data Product still deletes its own evaluations.

For completed evaluations, `level_state = unknown` requires a null level; `level_state = known` permits either an earned level or null when no level is earned. Failed attempts have no level state. Apply the same consistency rules to upstream observations, using `unknown` when there is no completed source assessment.

### Examples

IDs below are shortened for readability, and scores/fractions are rounded for display. Assume the other 11 checks pass and all 12 are applicable.

| Table | Stored values |
|---|---|
| `governance_evaluations` | `id = E1`, `data_product_id = D1`, `input_revision = 17`, `status = completed`, `ruleset_version = 1`, `score = 96.7`, `level = 3`, `level_name = Trusted`, `level_state = known` |
| `governance_check_results` | `evaluation_id = E1`, `check_key = reuse_target`, `weight = 1`, `required_level = 4`, `required_level_name = Adopted`, `observed_count = 3`, `eligible_count = null`, `target_count = 5`, `earned_fraction = 0.6` |
| `governance_resource_evidence` | `evaluation_id = E1`, `check_key = reuse_target`, `resource_kind = output_port`, `resource_id = OP1`, `finding = scope` |
| `governance_resource_evidence` | `evaluation_id = E1`, `check_key = reuse_target`, `resource_kind = data_product`, `resource_id = D2`, `finding = contributor` |
| `governance_resource_evidence` | `evaluation_id = E1`, `check_key = reuse_target`, `resource_kind = data_product`, `resource_id = D3`, `finding = contributor` |
| `governance_resource_evidence` | `evaluation_id = E1`, `check_key = reuse_target`, `resource_kind = data_product`, `resource_id = D4`, `finding = contributor` |

The fraction is `min(3 / 5, 1) = 0.6`. The score is `100 * (11 + 0.6) / 12 = 96.7%`; the partial reuse target prevents Adopted. Removing a consumer tomorrow does not change these rows. The next evaluation records the new count.

For request handling, 8 timely requests, 1 overdue pending and 1 late rejection produce:

| Table | Stored values |
|---|---|
| `governance_evaluations` | `id = E2`, `data_product_id = D1`, `input_revision = 18`, `ruleset_version = 1`, `evaluated_at = 2026-12-08T12:00:00Z` |
| `governance_check_results` | `evaluation_id = E2`, `check_key = request_handling`, `observed_count = 8`, `eligible_count = 10`, `target_count = null`, `earned_fraction = 0.8889` |
| `governance_request_handling_evidence` | `evaluation_id = E2`, `check_key = request_handling`, `arrival_window_start = 2026-11-08T12:00:00Z`, `arrival_window_end = 2026-12-07T12:00:00Z`, `response_target_seconds = 86400`, `on_time_target_fraction = 0.9`, `overdue_pending_count = 1`, `late_decision_count = 1`, `late_cancellation_count = 0` |

The fraction is `min((8 / 10) / 0.9, 1)`. It cannot be reconstructed from current requests after they change, which is why the counts and thresholds are snapshots.

### Cross-product queries

Consumer counts, schema coverage and request rates can be queried through columns; upstream observations and resource references use ordinary joins. Historical comparisons still need to account for assessment revisions, but do not require interpreting JSON payloads.

Cross-product queries select the latest completed evaluation per visible Data Product. Apply check authorization when filtering as well as displaying results, so filtering on a hidden check cannot reveal it.

An initial run evaluates existing products after deployment; new products become dirty on creation. Each successful coalesced refresh and each daily reconciliation records a completed evaluation. Several writes can share one refresh; history is an assessment history, not an audit log of every intermediate edit. No historical recalculation or backfill is required.

## Dependencies and publication

Build the graph from current active grants. Detect strongly connected components, including self-loops: their upstream-stability checks fail regardless of their previous levels. Process the remaining graph upstream first. No active upstreams makes the check inapplicable, allowing independent products to reach Trusted through the other gates.

For acyclic products, divide upstreams at Trusted or Adopted by the total number of upstream Data Products. If any upstream has no completed assessment or has `level_state = unknown`, return unknown instead. Use the last completed assessment after an upstream error, preserving its level state and showing its age.

| Upstream assessment | Effect on upstream stability |
|---|---|
| No completed assessment | Unknown |
| Completed, `level_state = unknown`, `level = null` | Unknown, including through further downstream products |
| Completed, `level_state = known`, `level = null` | Known failure to meet Trusted |
| Completed, `level_state = known`, level Registered or Discoverable | Known failure to meet Trusted |
| Completed, `level_state = known`, level Trusted or Adopted | Meets Trusted |

When the pair `(level_state, level)` changes, invalidate direct downstream products transactionally with publication. Repeated invalidations coalesce; propagation stops when that pair stops changing. Never interpret a cycle as permission to recursively evaluate it.

## Read API and UI

Propose read-only endpoints:

* `GET /v2/data_products/{id}/governance`: latest assessment and pending/stale state.
* `GET /v2/data_products/{id}/governance/history`: completed assessments for the selected time window.

Both use existing Data Product read authorization. No new mutation permission or public recalculation endpoint is needed. Apply existing resource visibility to every evidence reference on every read. If any reference is inaccessible or cannot be authorized after deletion, redact the entire check, including its fraction and contribution. Keep the aggregate unchanged as explicitly decided in the ADR. Do not expose raw exception messages through the read API.

Show score, maturity level, checks grouped by area, evaluation time and history in the Data Product's Scorecard tab. Explain each visible result and where to fix it. Mark rule changes in the history and retain the last completed result as stale while refresh is pending or failing. No settings screen, framework picker or new external-data setup is part of v1.

## Validation

Cover the defined checks and their exact boundaries: empty rich text, absent Output Ports, pending versus approved resource links, nested schema properties, duplicate consumers, Explorations, overlapping grants, expiry and revocation.

Cover request-cohort boundaries and recovery after late resolution; partial scores versus cumulative levels; unknown levels propagating through completed assessments across multiple dependency hops; known results with no earned level; cycle changes; port archival/deletion invalidating consuming products without a producer-level change; and downstream convergence.

Also cover writes and topology changes arriving during a batch; rollback without invalidation; one active worker across replicas and recovery after lock loss; failed retries sharing a revision with at most one completion; immutable counts and upstream observations after live data changes; retained evidence after referenced-resource deletion; invalid resource kinds or duplicate references; contradictory counts; and redaction on current, historical and filtered reads.

The implementation must also verify schema replacement, relationship deletion and non-HTTP write paths. Check the scorecard with existing sample products and a product with no setup: no configuration should be required, and missing metadata must lead to clear corrective actions rather than an empty screen.
