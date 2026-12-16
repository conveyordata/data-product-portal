# Built-in computational governance v1: implementation reference

This reference implements [Computational Governance](../0033-computational-governance-v1.md). The ADR defines the checks, scoring and visibility policy; this document covers the backend flow and storage.

## Implementation shape

Use one assessment service and one background task. Each built-in check implements a small shared interface over the facts loaded by the service:

```text
daily run -> load products and their dependency graph
          -> for each product, upstream first:
               load inputs once
               calculate all checks and score
               save results
```

Keep check keys and weights in backend code. The frontend maps each revision and check key to translated display metadata, including nested glossary terms. The calculation functions consume the loaded facts; they do not each fetch their own data. There is no plugin discovery, policy configuration, per-check scheduling or runtime policy selection.

One integer constant identifies the current `assessment_revision`; only the current evaluator runs. Retain immutable descriptions for older revisions, including display metadata, weights and the evidence readers needed to explain their results. Select these by the stored revision and check key, never by today's definitions. The revision is not a scheduling counter or selectable policy.

Adding a check means adding its calculation and assessment description and incrementing the revision. The next daily run evaluates all products with the new assessment. New evidence shapes require structured columns or tables and may need a migration. No policy-activation step is needed.

## Reading inputs

Load documentation, active Output Ports, approved Technical Asset links/configurations, schema properties, existing quality summaries, grants and completed upstream assessments. Reuse `InputPort.active_grants` semantics, including dates and revocation. Count distinct Consuming Data Products, excluding Explorations and self-consumption. Active consumption passes when the count is at least one and otherwise fails; it has no partial credit or separate target.

Check readable rich-text content, not editor markup. Include nested schema properties. Configuration presence needs no platform call, and schema metadata needs no new ingestion mechanism.

### Reported quality

Reuse the existing latest-quality-summary selection (`created_at`, then ID, descending) for each active Output Port. Set `eligible_count` to the number of active Output Ports and `observed_count` to the number whose latest `overall_status` is `success`. The fraction is `observed_count / eligible_count`; an active Output Port without a summary does not pass, and zero active Output Ports makes the check inapplicable. Evidence records each active Output Port and its latest summary, if present.

`warning`, `failure`, `error` and `unknown` reports count as not passing, not as evaluator errors. Preserve the actual reported status and time; do not infer test counts, apply freshness thresholds or execute quality tests. Access-request handling speed and its cohort calculations are not implemented in v1.

## Daily evaluation

Run one active worker across replicas, using a global database advisory lock held on its connection across per-product transactions. Process products sequentially, keep synchronous database work off the event loop, and stop if the lock connection is lost. No per-product worker pool or external job system is needed.

The initial three-check release claims one run per UTC calendar day, including on startup, and snapshots the Data Product IDs for that run. A unique schedule prevents a restarted or second worker from starting another run for the same day. Later checks that depend on upstream scores will also require capturing the active dependency graph, detecting cycles and processing upstream products first. Changes after inputs are read are picked up in a later daily run; v1 does not track input invalidations.

Log evaluation errors without blocking other products. Retain the last completed result as stale; a failed product is evaluated again in the next daily run. If a run is interrupted, products not evaluated in that run retain their last result and are included in the next run.

## Proposed data model

Use structured columns and tables for runs, evaluations, check results, evidence and resource references. Executable checks and assessment definitions stay in code.

The initial three-check implementation stores completed evaluations and separate
failed attempts. This keeps evaluation rows as completed snapshots, so latest
and history reads do not need to filter failed rows. A failed attempt is recorded
after the product transaction rolls back. Run status and the UTC schedule record
completed, failed and interrupted runs; upstream observations are deferred to later work.

```text
governance_runs
  id PK, scheduled_for, started_at, completed_at, status

governance_evaluations
  id PK, run_id FK, data_product_id FK
  evaluated_at
  score
  assessment_revision

governance_evaluation_failures
  run_id, data_product_id -- composite PK
  failed_at, error_type

governance_check_results
  evaluation_id FK, check_key -- composite PK
  earned_fraction, reason, observed_at
  observed_count, eligible_count

governance_output_port_observations
  evaluation_id, check_key -- composite FK -> governance_check_results
  output_port_id
  observed_count, eligible_count
  summary_id, reported_at, overall_status

governance_upstream_observations
  evaluation_id, check_key -- composite FK -> governance_check_results
  upstream_product_id
  source_evaluation_id, source_evaluated_at
  observed_score, source_was_stale

governance_resource_references
  evaluation_id, check_key -- composite FK -> governance_check_results
  kind, resource_id
```

Use UUID identities, integer counts, timezone-aware timestamps and numeric fractions/scores. The observation and reference tables use the check result's composite key as a foreign key and cascade from it. Enforce one observation per Output Port or upstream Data Product per check and unique `(evaluation_id, check_key, kind, resource_id)` references.

### Results and evidence

* Completed evaluations and failed attempts are stored separately. Failed attempts publish no score, checks or evidence.
* `score` is null when no applicable positive-weight checks exist or a positively weighted check is unknown. A score of zero is a known completed result, not an unavailable assessment.
* `earned_fraction` stores the result, not a duplicate pass/fail flag. A null fraction requires a `reason` distinguishing inapplicable from unknown; missing expected information instead earns zero. Reasons also identify dependency cycles.
* `observed_at` records when the evaluator read the inputs. The scorecard shows evaluation age and errors, but v1 does not track whether an input changed since evaluation. A quality report's own timestamp remains in its evidence; rereading an old report does not make the report newer. External freshness policies are outside v1.
* Evidence snapshots the facts actually used, not today's related objects or a copy of every schema property's text.

Check-result counts record the observed and eligible totals where applicable. Presence checks record an observed count; coverage checks record both counts. Per-Output-Port counts explain resource, schema and property coverage, including nested properties. For reported quality, store one port observation per active Output Port: a missing report has null summary ID, time and status; otherwise those columns snapshot its latest summary. Upstream observations snapshot each upstream's score and source assessment, with nulls when the source or score is unavailable. Unknown quantities stay null, not zero.

The shared resource-reference table uses `kind` and `resource_id`. Capture all scoped Output Ports and contributing resources, including Input Ports and Output Ports that authorize restricted relationships. Quality-report Output Ports also belong here. Observation IDs must be covered by the appropriate authorizable references; redaction uses this common table.

Publish each completed evaluation, its check results, observations and references in one transaction. SQL constrains fractions to 0-1, scores to 0-100, counts to non-negative values and observed counts not to exceed eligible counts when both are present. Construct results and evidence together during assessment rather than recalculating them during persistence.

Allow only one completed evaluation per `(run_id, data_product_id)` through a partial unique constraint. Completed rows are immutable. Cascade deletion from the assessed product through its evaluations and check results, but never from referenced live resources: captured resource, summary and upstream IDs are historical observations, not live-resource FKs.

### Examples

IDs below are shortened for readability. Active consumption needs at least one distinct Consuming Data Product and gives no partial credit.

Assume all 11 checks are applicable, the other ten pass, and there are no active consumers.

| Table                      | Stored values                                                                                                                                                                       |
|----------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `governance_evaluations`   | `id = E1`, `run_id = R1`, `data_product_id = D1`, `status = completed`, `assessment_revision = 1`, `score = 90.9`                                                                   |
| `governance_check_results` | `evaluation_id = E1`, `check_key = active_consumption`, `earned_fraction = 0`, `reason = null`, `observed_at = 2026-12-09T08:00:00Z`, `observed_count = 0`, `eligible_count = null` |

Revision 1's code description supplies weight 1. A `governance_resource_references` row for `E1` and `active_consumption` records `kind = output_port` and `resource_id = OP1`.

The score is `100 * 10 / 11 = 90.9%`. Adding a consumer tomorrow does not change these rows; the next evaluation records the new count.

In a separate quality example, three active Output Ports have latest statuses `success`, `success` and `warning`; a fourth has no report. Store one `reported_quality` result with `earned_fraction = 2 / 4`, `observed_count = 2` and `eligible_count = 4`. Store four port observations, three with report snapshots and one with null report fields, plus references for all four Output Ports. The unreported port does not pass. With no active Output Ports, use a null fraction and reason `inapplicable`; no new integration is needed for the other checks.

## Dependencies and publication

Build the graph from active grants. Detect cycle members, including self-loops, and fail their upstream check with reason `dependency_cycle`. No active upstreams makes the check inapplicable; this does not block creating Input Ports.

For acyclic products, divide upstreams whose latest available score is greater than 75% by the total number of upstream Data Products. A score of exactly 75% does not pass. If any upstream has no completed assessment or has an unavailable score, return unknown instead. Use the last completed assessment after an upstream error, preserving its score availability and showing its age.

| Upstream assessment                             | Effect on upstream stability                           |
|-------------------------------------------------|--------------------------------------------------------|
| No completed assessment                         | Unknown                                                |
| Completed with unavailable score                | Unknown, including through further downstream products |
| Completed with available score at or below 75%  | Known failure                                          |
| Completed with available score greater than 75% | Pass                                                   |

Evaluate products outside a cycle after their upstreams in the same daily run. If an upstream evaluation fails, use its last completed assessment as stale. Never recursively call score calculations.

## Read API and UI

* `GET /v2/data_products/{id}/computational_governance`: latest assessment, evaluation age and errors.
* `GET /v2/data_products/{id}/computational_governance/history`: completed assessments for the selected time window.

Select the latest completed assessment by evaluation time, with ID as a tie-breaker; show subsequent errors separately without exposing raw exceptions. Keep completed assessments for the product's lifetime, initially showing six months. Each completed daily evaluation produces a history entry.

The history endpoint accepts inclusive UTC `since` and `until` dates. Without
`since`, it starts 180 days before `until`, or before today if `until` is absent.
The current endpoint reports later failures and interrupted runs separately from
the latest completed assessment. A failed first attempt has no assessment.
Without an assessment, an interrupted run is reported if it started on or after
the Data Product's creation; if the creation time is missing, it is reported
conservatively.

Use existing Data Product read authorization and reauthorize each check's resource-reference rows through existing resource/Input Port visibility rules before serializing evidence. Inaccessible or deleted resources redact the whole check, not the shared aggregate. Omit fractions, counts, contributions, resource IDs and links from its API response, and disable opening those check details in the UI. Apply the same rule to history and any cross-product filters; hiding UI details alone is insufficient. Aggregate-inference prevention is outside v1. Show age, errors and revision markers as specified by the ADR; no settings or refresh API is needed.

## Validation

* Check calculations and edge cases: empty rich text/schema, nested properties, active grants and distinct consumers; zero versus one consumer for the binary active-consumption check; upstream scores at, below and above 75%.
* Quality reports: no active Output Ports, no reports, partial port coverage, every supported status, latest-report selection, overwritten reports and immutable quality evidence.
* Partial scores versus unavailable scores caused by unknown inputs; multi-hop unknown propagation and cycles.
* Daily scheduling, upstream-first ordering, changes during a run, evaluation failures and interrupted runs, including worker lock loss.
* Relational constraints, complete shared references and current/historical/filter authorization, including deleted resources.
* Immutable history, report replacement, schema migrations and old revision metadata/evidence readers after checks change or are removed.
* Existing sample products and a product with no setup: useful corrective actions, not an empty scorecard.
