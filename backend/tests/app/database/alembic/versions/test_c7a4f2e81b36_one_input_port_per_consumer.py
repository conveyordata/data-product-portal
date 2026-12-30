from datetime import date, datetime
from uuid import uuid4

import pytest
from sqlalchemy import insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.abstract_data_product.input_ports.enums import (
    InputPortRequestDecision as Decision,
)
from app.abstract_data_product.input_ports.enums import InputPortStatus as Status
from app.abstract_data_product.input_ports.model import InputPort, InputPortRequest
from app.configuration.access_durations.enums import AccessDurationType
from tests import engine
from tests.factories import DataProductFactory, OutputPortFactory, UserFactory
from tests.migration_util import before_migration

REVISION = "c7a4f2e81b36"

pytestmark = pytest.mark.commits

PENDING = {"decision": Decision.PENDING}
ACTIVE = {"decision": Decision.APPROVED}
DENIED = {"decision": Decision.DENIED, "decision_note": "No"}
CANCELLED = {"decision": Decision.CANCELLED}
REVOKED = {"decision": Decision.APPROVED, "revoked_at": datetime(2026, 2, 1)}
EXPIRED = {"decision": Decision.APPROVED, "valid_until": date(2026, 2, 1)}


@pytest.mark.parametrize(
    ("links", "expected_status", "expected_decisions"),
    [
        pytest.param(
            [(Status.REVOKED, REVOKED), (Status.APPROVED, ACTIVE)],
            Status.APPROVED,
            [Decision.APPROVED, Decision.APPROVED],
            id="revoked-and-active",
        ),
        pytest.param(
            [(Status.APPROVED, ACTIVE), (Status.PENDING, PENDING)],
            Status.APPROVED,
            [Decision.APPROVED, Decision.PENDING],
            id="active-and-pending",
        ),
        pytest.param(
            [(Status.PENDING, PENDING)] * 3,
            Status.PENDING,
            [Decision.CANCELLED, Decision.CANCELLED, Decision.PENDING],
            id="all-pending",
        ),
        pytest.param(
            [(Status.PENDING, PENDING), (Status.DENIED, DENIED)],
            Status.DENIED,
            [Decision.CANCELLED, Decision.DENIED],
            id="pending-and-denied",
        ),
        pytest.param(
            [(Status.DENIED, DENIED), (Status.PENDING, PENDING)],
            Status.PENDING,
            [Decision.DENIED, Decision.PENDING],
            id="denied-and-pending",
        ),
        pytest.param(
            [(Status.PENDING, PENDING), (Status.CANCELLED, CANCELLED)],
            Status.PENDING,
            [Decision.PENDING, Decision.CANCELLED],
            id="pending-and-cancelled",
        ),
        pytest.param(
            [(Status.PENDING, PENDING), (Status.APPROVED, ACTIVE)],
            Status.APPROVED,
            [Decision.CANCELLED, Decision.APPROVED],
            id="pending-and-active",
        ),
        pytest.param(
            [(Status.REVOKED, REVOKED), (Status.PENDING, PENDING)],
            Status.REVOKED,
            [Decision.APPROVED, Decision.PENDING],
            id="revoked-and-pending",
        ),
        pytest.param(
            [(Status.DENIED, DENIED), (Status.EXPIRED, EXPIRED)],
            Status.EXPIRED,
            [Decision.DENIED, Decision.APPROVED],
            id="denied-then-expired",
        ),
        pytest.param(
            [(Status.EXPIRED, EXPIRED), (Status.DENIED, DENIED)],
            Status.DENIED,
            [Decision.APPROVED, Decision.DENIED],
            id="expired-then-denied",
        ),
        pytest.param(
            [(Status.CANCELLED, CANCELLED)] * 2,
            Status.CANCELLED,
            [Decision.CANCELLED, Decision.CANCELLED],
            id="all-cancelled",
        ),
        pytest.param(
            [(Status.PENDING, PENDING)],
            Status.PENDING,
            [Decision.PENDING],
            id="no-duplicate",
        ),
    ],
)
def test_upgrade__merges_duplicates_into_the_oldest(
    session: Session, links, expected_status, expected_decisions
):
    consumer = {
        "dataset_id": OutputPortFactory().id,
        "consuming_abstract_data_product_id": DataProductFactory().id,
    }
    user_id = UserFactory().id
    session.commit()  # allow-commit

    input_ports = [
        {
            "id": uuid4(),
            "status": status,
            "created_on": datetime(2026, 1, day),
            **consumer,
        }
        for day, (status, _) in enumerate(links, start=1)
    ]
    requests = [
        {
            "id": uuid4(),
            "input_port_id": input_port["id"],
            "created_on": input_port["created_on"],
            "requested_on": input_port["created_on"],
            "justification": "Need it",
            "access_duration_type": AccessDurationType.PERMANENT,
            "requested_by_id": user_id,
            **request,
        }
        for input_port, (_, request) in zip(input_ports, links, strict=True)
    ]
    with before_migration(REVISION), engine.begin() as connection:
        for input_port in reversed(input_ports):
            connection.execute(insert(InputPort), input_port)
        for request in requests:
            connection.execute(insert(InputPortRequest), request)

    kept = session.scalars(
        select(InputPort).options(selectinload(InputPort.requests))
    ).one()
    assert kept.id == input_ports[0]["id"]
    assert [request.id for request in kept.requests] == [row["id"] for row in requests]
    assert [request.decision for request in kept.requests] == expected_decisions
    assert kept.status == expected_status
    kept.recompute_status()
    assert kept.status == expected_status

    with (
        pytest.raises(
            IntegrityError, match="uq_input_ports_abstract_data_product_per_output_port"
        ),
        engine.begin() as connection,
    ):
        connection.execute(
            insert(InputPort), {"id": uuid4(), "status": Status.PENDING, **consumer}
        )
