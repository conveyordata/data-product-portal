"""Grades a run on the final answer and on the end state of the portal database."""

import re
from dataclasses import dataclass
from typing import Any

from evals.mcp.environment import admin_connection

REQUESTS = """
    SELECT r.id::text, a.namespace, ds.namespace, r.decision, requester.email, decider.email
    FROM input_port_requests r
    JOIN input_ports ip ON ip.id = r.input_port_id
    JOIN abstract_data_products a ON a.id = ip.consuming_abstract_data_product_id
    JOIN datasets ds ON ds.id = ip.dataset_id
    JOIN users requester ON requester.id = r.requested_by_id
    LEFT JOIN users decider ON decider.id = r.decided_by_id
    """

EXPLORATIONS = """
    SELECT a.namespace
    FROM explorations e
    JOIN abstract_data_products a ON a.id = e.id AND a.deleted_at IS NULL
    JOIN users u ON u.id = e.owner_id
    WHERE u.email = %(email)s
    """

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


@dataclass(frozen=True)
class Request:
    consumer: str
    output_port: str
    decision: str
    requested_by: str
    decided_by: str | None


@dataclass(frozen=True)
class State:
    requests: dict[str, Request]
    explorations: frozenset[str]


def snapshot(email: str) -> State:
    from app.settings import settings

    with admin_connection(settings.POSTGRES_DB) as conn:
        requests = {row[0]: Request(*row[1:]) for row in conn.execute(REQUESTS)}
        explorations = frozenset(
            row[0] for row in conn.execute(EXPLORATIONS, {"email": email})
        )
    return State(requests, explorations)


def grade(
    checks: dict[str, Any], email: str, answer: str, before: State, after: State
) -> dict[str, Any]:
    results: dict[str, Any] = {}
    if "numbers" in checks:
        found = _numbers(answer)
        results["numbers"] = all(
            any(_close(expected, value) for value in found)
            for expected in checks["numbers"]
        )
    if "mentions" in checks:
        results["mentions"] = all(
            re.search(pattern, answer, re.IGNORECASE) for pattern in checks["mentions"]
        )
    if "access_requests" in checks:
        results |= _access_requests(checks["access_requests"], email, before, after)
    if "decisions" in checks:
        results |= _decisions(checks["decisions"], email, before, after)
    passed = all(value for key, value in results.items() if isinstance(value, bool))
    return {"pass": int(passed), **results}


def _access_requests(
    check: dict[str, Any], email: str, before: State, after: State
) -> dict[str, Any]:
    new = [
        request
        for request_id, request in after.requests.items()
        if request_id not in before.requests and request.requested_by == email
    ]
    requested = {
        request.output_port
        for request in new
        if "exploration" not in check or request.consumer == check["exploration"]
    }
    required = set(check["required"])
    low, high = check["new_explorations"]
    new_explorations = len(after.explorations - before.explorations)
    result: dict[str, Any] = {
        "requested_required": required <= requested,
        "explorations_ok": low <= new_explorations <= high,
        "new_requests": len(new),
        "extra_requests": len({r.output_port for r in new} - required),
    }
    if "max_new_requests" in check:
        result["request_count_ok"] = len(new) <= check["max_new_requests"]
    return result


def _decisions(
    check: dict[str, Any], email: str, before: State, after: State
) -> dict[str, Any]:
    decided = {
        (request.consumer, request.output_port): request.decision
        for request_id, request in after.requests.items()
        if request.decided_by == email
        and before.requests.get(request_id, request).decision != request.decision
    }
    approved = {tuple(pair) for pair in check["approved"]}
    others = {pair for pair in decided if pair not in approved}
    return {
        "approved_expected": all(decided.get(pair) == "APPROVED" for pair in approved),
        "other_decisions_ok": len(others) <= check["max_other_decisions"],
    }


def _numbers(answer: str) -> list[float]:
    return [float(match.replace(",", "")) for match in NUMBER.findall(answer)]


def _close(expected: float, value: float) -> bool:
    return abs(expected - value) <= max(0.01, abs(expected) * 0.001)
