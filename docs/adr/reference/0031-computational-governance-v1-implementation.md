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

## Code-owned policy

Use ordinary backend functions and one fixed list of definitions. A definition contains a stable key, version, area, display name, weight 1 and optional required level. There is no database definition table, runtime plugin discovery or deployment configuration.

For example, `reuse_target` version 1 computes `min(count / 5, 1)`. It records the count, target and contributing resource references. Changing the target, meaning, evidence or scoring requires a new check version in a Portal release, including changes introduced through shared helpers. Changing only a weight does not require a new check version; changing aggregation or level rules requires a new ruleset version. Tests and review must prevent an existing key and version from silently acquiring different behavior. Existing evaluator implementations do not have to remain runnable once replaced.

During a rolling deployment, workers can run different Portal releases. Each evaluation must use one release's complete definitions and policy and record the versions, weights and gates actually used, rather than relabel a result with the newest release's versions. The same per-product coordination applies across releases.

Persist `earned_fraction` and an optional reason distinguishing missing evidence, inapplicability and unknown input. Pass, partial and fail derive from fractions 1, between 0 and 1, and 0; do not store a second outcome. Inapplicable and unknown results have null fractions. An unknown required check makes score and level unavailable; an unknown positively weighted non-gate check makes only the score unavailable. No positively weighted applicable checks means unavailable, not zero.

The evidence must justify the fraction. Missing expected evidence produces fraction 0 with a reason; contradictory evidence or an unsupported claimed fraction fails the evaluation. A completed evaluation may have a null score or level because a check is unknown; that is distinct from an evaluation error.

### Adding or changing a check

1. Add the evaluator and its stable key, version, weight and level requirement to the built-in definitions. Reuse an existing evidence shape or add explicit columns/a dedicated table when the new facts require one. Review helper changes for effects on existing check versions.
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
| Output Port creation, status, deletion or owning product | Old and new owning products as applicable |
| Technical Asset status/configuration or link approval/removal | Products owning affected Output Ports |
| Schema ingestion or replacement | Product owning the Output Port |
| Input Port request creation, decision or cancellation | Producing product for request handling |
| Grant approval, revocation, validity or Input Port removal | Producing product for consumption; consuming product for upstream stability |
| Upstream level or availability changes | Direct downstream products; propagate through affected descendants |
| Check definitions or scoring policy in a release | All Data Products |
| Clock advances, daily reconciliation | All Data Products, including those without writes |

Metadata-only edits cannot be assumed to emit all required events today. In particular, schema ingestion replaces schema rows directly, and request changes have their own write paths. Add invalidation to the relevant service transactions; do not rely solely on existing outbound webhooks. Capture old relationship IDs before deletion or reassignment.

V1 can reevaluate all built-in checks for each affected product rather than maintain a fine-grained execution graph per check. The dependency table determines which products are dirty. This trades a small amount of repeated local computation for fewer invalidation paths and no generic rules engine.

## Proposed data model

Store results and all v1 evidence in explicit columns and related rows. Reuse count fields where their meaning is shared; use dedicated evidence tables for request handling and upstream observations. There is no JSON evidence column or arbitrary key/value table.

### `governance_refresh_state`

One row per Data Product, deleted with it.

| Column | Purpose |
|---|---|
| `data_product_id` | Primary key and cascading Data Product FK |
| `requested_revision`, `evaluated_revision` | Monotonic counters; unequal means pending work |
| `requested_at`, `last_attempt_at` | Refresh scheduling and operational visibility |

Increment `requested_revision` in the same transaction as the input change. Daily reconciliation also increments it to schedule time-based work. Workers serialize evaluation per product using database locking; an in-process lock is insufficient across replicas. Read a target revision and the inputs from one consistent database snapshot, then only advance `evaluated_revision` to that revision after successful publication. A newer invalidation remains pending and the published result is marked stale until it is processed. Retry failed work with backoff and log errors explicitly.

### `governance_evaluations`

| Column | Purpose |
|---|---|
| `id`, `data_product_id` | Primary key and cascading Data Product FK |
| `input_revision`, `evaluation_order` | Revision assessed and monotonic order assigned under the product lock |
| `trigger` | Internal invalidation or daily reconciliation |
| `evaluated_at`, `status`, `error` | Evaluation time and completed/failed attempt information |
| `score`, `level`, `level_name` | Nullable aggregate result; failed attempts publish neither |
| `ruleset_version` | Scoring and maturity policy used |

### `governance_check_results`

| Column | Purpose |
|---|---|
| `evaluation_id`, `check_key` | Composite primary key; cascading evaluation FK |
| `check_version`, `area`, `display_name` | Actual definition and presentation metadata used |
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
| `source_was_stale` | Whether the upstream result was already stale when used |

A source evaluation with no earned level differs from no source evaluation. Store cycle membership on the check through the `dependency_cycle` evidence reason, rather than trying to justify it from previous levels. Upstream product and source evaluation IDs are historical references, not cascading FKs to live resources.

### `governance_resource_evidence`

Relational references for checks' scope, contributors and affected resources. Upstream product and assessment observations already live in `governance_upstream_evidence`; include both tables when authorizing a check.

| Column | Purpose |
|---|---|
| `id` | Primary key |
| `evaluation_id`, `check_key` | Composite cascading FK to the check result |
| `data_product_id`, `output_port_id`, `technical_asset_id`, `input_port_id` | Exactly one non-null typed UUID reference per row |
| `finding` | Fixed enum: `scope`, `contributor`, `unconfigured_resource`, `missing_schema`, `missing_type` or `missing_description` |

Use explicit resource columns rather than arbitrary property names or JSON paths. Prevent duplicate references with the same finding within a check. References are captured IDs, not FKs that delete historical rows when a resource disappears. Resolve and authorize them on read; a missing resource redacts the whole check without deleting its stored facts.

Record all scoped active Output Ports, not just failures. Add contributing Technical Assets for configured resources and distinct Consuming Data Products for reuse. For upstream stability, record the Input Ports and upstream Output Ports establishing the relationships; seeing an upstream product alone does not grant access to a restricted relationship. Apply existing Input Port visibility as well as resource visibility.

For schema checks, record affected Output Ports with the corresponding finding; v1 stores aggregate property counts and links to the affected ports, not a copy of every schema property or its text. Product documentation checks need no extra reference beyond their owning Data Product.

### Integrity and history

Constrain non-negative weights and counts, fractions in 0-1, valid levels and unique evaluation/check pairs. Require positive count targets and response durations, a request target fraction greater than 0 and at most 1, and ordered cohort boundaries. When both counts are known, an observed coverage/rate count cannot exceed its eligible count. Validate the required evidence shape for each check, request count totals, and upstream counts against the captured upstream rows. Publish a completed evaluation, its checks and all evidence atomically. Failed attempts retain an error but no published check or evidence rows.

Validate the built-in policy's positive total weight and valid level requirements before evaluation. A product-specific empty applicable denominator still yields a null score. Keep failed attempts observable separately from the latest completed result. Order current results by evaluation order, not completion timestamp. Keep history for the product's lifetime and show the latest six months initially.

Use UUIDs for identities, big integers for revisions, counts and evaluation order, timezone-aware timestamps, numeric columns for scores/fractions/weights, small integers for ordered levels, and text or enums for keys, names, reasons and statuses. Enforce unique `(data_product_id, evaluation_order)`. Evidence rows are immutable with their completed evaluation and cascade only from that evaluation/check, not from referenced live resources. Deleting the assessed Data Product still deletes its own evaluations.

### Examples

IDs below are shortened for readability, and scores/fractions are rounded for display. Assume the other 11 checks pass and all 12 are applicable.

| Table | Stored values |
|---|---|
| `governance_evaluations` | `id = E1`, `data_product_id = D1`, `score = 96.7`, `level = 3`, `level_name = Trusted` |
| `governance_check_results` | `evaluation_id = E1`, `check_key = reuse_target`, `check_version = 1`, `weight = 1`, `required_level = 4`, `required_level_name = Adopted`, `observed_count = 3`, `eligible_count = null`, `target_count = 5`, `earned_fraction = 0.6` |
| `governance_resource_evidence` | Four rows for `E1 / reuse_target`: scope Output Port `OP1`; contributing Data Products `D2`, `D3`, `D4` |

The fraction is `min(3 / 5, 1) = 0.6`. The score is `100 * (11 + 0.6) / 12 = 96.7%`; the partial reuse target prevents Adopted. Removing a consumer tomorrow does not change these rows. The next evaluation records the new count.

For request handling, 8 timely requests, 1 overdue pending and 1 late rejection produce:

| Table | Stored values |
|---|---|
| `governance_evaluations` | `id = E2`, `evaluated_at = 2026-12-08T12:00:00Z` |
| `governance_check_results` | `evaluation_id = E2`, `check_key = request_handling`, `observed_count = 8`, `eligible_count = 10`, `target_count = null`, `earned_fraction = 0.8889` |
| `governance_request_handling_evidence` | `evaluation_id = E2`, `check_key = request_handling`, `arrival_window_start = 2026-11-08T12:00:00Z`, `arrival_window_end = 2026-12-07T12:00:00Z`, `response_target_seconds = 86400`, `on_time_target_fraction = 0.9`, `overdue_pending_count = 1`, `late_decision_count = 1`, `late_cancellation_count = 0` |

The fraction is `min((8 / 10) / 0.9, 1)`. It cannot be reconstructed from current requests after they change, which is why the counts and thresholds are snapshots.

### Cross-product queries

Consumer counts, schema coverage and request rates can be queried through columns; upstream observations and resource references use ordinary joins. Historical comparisons still need to account for check and ruleset versions, but do not require interpreting JSON payloads.

Cross-product queries select the latest completed evaluation per visible Data Product. Apply check authorization when filtering as well as displaying results, so filtering on a hidden check cannot reveal it.

An initial run evaluates existing products after deployment; new products become dirty on creation. Each successful coalesced refresh and each daily reconciliation records a completed evaluation. Several writes can share one refresh; history is an assessment history, not an audit log of every intermediate edit. No historical recalculation or backfill is required.

## Dependencies and publication

Build the graph from current active grants. Detect strongly connected components, including self-loops: their upstream-stability checks fail regardless of their previous levels. Process the remaining graph upstream first. No active upstreams makes the check inapplicable, allowing independent products to reach Trusted through the other gates.

For acyclic products, divide upstreams at Trusted or Adopted by the total number of upstream Data Products. If any upstream has never completed an evaluation, return unknown instead. A completed result with a null level does not pass. Use the last completed level after an upstream error and surface its age in evidence.

When a level or its availability changes, invalidate direct downstream products transactionally with publication. Repeated invalidations coalesce; propagation stops when the relevant level/availability stops changing. Never interpret a cycle as permission to recursively evaluate it.

## Read API and UI

Propose read-only endpoints:

* `GET /v2/data_products/{id}/governance`: latest assessment and pending/stale state.
* `GET /v2/data_products/{id}/governance/history`: completed assessments for the selected time window.

Both use existing Data Product read authorization. No new mutation permission or public recalculation endpoint is needed. Apply existing resource visibility to every evidence reference on every read. If any reference is inaccessible or cannot be authorized after deletion, redact the entire check, including its fraction and contribution. Keep the aggregate unchanged as explicitly decided in the ADR. Do not expose raw exception messages through the read API.

Show score, maturity level, checks grouped by area, evaluation time and history in the Data Product's Scorecard tab. Explain each visible result and where to fix it. Mark rule changes in the history and retain the last completed result as stale while refresh is pending or failing. No settings screen, framework picker or new external-data setup is part of v1.

## Validation

Cover the defined checks and their exact boundaries: empty rich text, absent Output Ports, pending versus approved resource links, nested schema properties, duplicate consumers, Explorations, overlapping grants, expiry and revocation.

Cover request-cohort boundaries and recovery after late resolution; partial scores versus cumulative levels; unknown upstream initialization; cycles and downstream convergence; changes committed while evaluation is running; rollback without invalidation; replica coordination and rolling releases; immutable counts and upstream observations after live data changes; retained evidence after referenced-resource deletion; contradictory counts and invalid resource references; and redaction on current, historical and filtered reads.

The implementation must also verify schema replacement, relationship deletion and non-HTTP write paths. Check the scorecard with existing sample products and a product with no setup: no configuration should be required, and missing metadata must lead to clear corrective actions rather than an empty screen.
