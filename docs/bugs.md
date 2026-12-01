# Bug list

Bugs found by the bug-finder background agent. It runs every Wednesday, adds what it finds as `open` and marks bugs `fixed` once they no longer happen. It never fixes them.

Triage in the pull request that adds them: change a risk, or set a row to `rejected` with the reason. Merging the pull request means the rows are triaged. Always merge it, never close it: reject rows instead. Refer to a bug by its ID; when you take one up, link its issue or pull request in the row.

## Risk

- critical: data loss, a security or access leak, or the portal unusable.
- high: wrong behaviour on a common path, with no workaround.
- medium: wrong behaviour in an edge case, or there is a workaround.
- low: unlikely to happen, or minor impact.

## Status

- open: found and not fixed yet.
- rejected: not a bug, or not worth fixing. The reason is in the row.
- fixed: no longer happens. The row links the fix.

## Bugs

| ID | Bug | Where | Risk | Status | Found | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| BUG-001 | Revoking an Input Port only revokes the newest active grant. After a renewal two approved grants overlap, so the older one stays valid and the consumer keeps access with status `approved`. In memory repro: grant A (valid 25 more days) and newer grant B; revoke B; status stays approved and A is the active grant. Expected: revoked. | [active_grant](https://github.com/conveyordata/data-product-portal/blob/main/backend/app/abstract_data_product/input_ports/model.py#L112), [revoke](https://github.com/conveyordata/data-product-portal/blob/main/backend/app/abstract_data_product/service.py#L462) | high | open | 2026-12-01 | Same in [revoke_output_port_as_input_port](https://github.com/conveyordata/data-product-portal/blob/main/backend/app/data_products/output_ports/input_ports/service.py#L227). |
| BUG-002 | The default graph (no Output Port nodes) never animates approved Input Port edges: it compares the status value `approved` to `DecisionStatus.APPROVED.name` (`APPROVED`). Checked: `InputPortStatus.APPROVED == DecisionStatus.APPROVED.name` is False. | [graph/service.py](https://github.com/conveyordata/data-product-portal/blob/main/backend/app/graph/service.py#L230) | medium | open | 2026-12-01 | The Output Port nodes branch compares with `.value` and works. |
| BUG-003 | The access duration configuration accepts zero or negative `days`. With `days=-5` every time bound grant gets a `valid_until` in the past: it is approved and expired at once. | [AccessDurationUpdate](https://github.com/conveyordata/data-product-portal/blob/main/backend/app/configuration/access_durations/schema_request.py#L6), [approve_request](https://github.com/conveyordata/data-product-portal/blob/main/backend/app/data_products/output_ports/input_ports/service.py#L141) | medium | open | 2026-12-01 | Verified: schema validation returns the model for `days=-5`. |
| BUG-004 | Updating a Data Product, Output Port or Technical Asset skips falsy values (`setattr(...) if v else None`), so `about` or `description` can't be cleared with an empty string: the update returns success but nothing changes. | [data_products](https://github.com/conveyordata/data-product-portal/blob/main/backend/app/data_products/service.py#L337), [output_ports](https://github.com/conveyordata/data-product-portal/blob/main/backend/app/data_products/output_ports/service.py#L522), [technical_assets](https://github.com/conveyordata/data-product-portal/blob/main/backend/app/data_products/technical_assets/service.py#L442) | medium | open | 2026-12-01 | Verified: `about=""` is kept by the schema as set, then dropped by the check. |
| BUG-005 | A time bound grant of N days is valid for N+1 days: `valid_until = today + N` and `active_grant` is inclusive (`valid_until >= today`), on top of the approval day. A 1 day grant lasts today and tomorrow. | [approve_request](https://github.com/conveyordata/data-product-portal/blob/main/backend/app/data_products/output_ports/input_ports/service.py#L141), [active_grant](https://github.com/conveyordata/data-product-portal/blob/main/backend/app/abstract_data_product/input_ports/model.py#L123) | low | open | 2026-12-01 | Edge of the range. |
| BUG-006 | "My requests" with `hide_old_inactive` hides every request older than 30 days that is not pending, including approved grants that are still active (a 90 day grant requested 40 days ago). The filter looks at `requested_on`, not at whether the request is still active. | [get_user_requests](https://github.com/conveyordata/data-product-portal/blob/main/backend/app/data_products/output_ports/input_ports/service.py#L421) | low | open | 2026-12-01 | By code reading. |
