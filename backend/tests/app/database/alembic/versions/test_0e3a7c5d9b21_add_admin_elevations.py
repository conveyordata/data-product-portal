from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import column, delete, insert, select, table
from sqlalchemy.dialects.postgresql import insert as pg_insert

from tests import engine
from tests.migration_util import before_migration

REVISION = "0e3a7c5d9b21"
SYSTEM_ACCOUNT = "systemaccount@noreply.com"
SYSTEM_ACCOUNT_EXTERNAL_ID = "systemaccount_bot"
ADMIN_ROLE_ID = UUID(int=0)

identities = table("identities", column("id"), column("type"), column("external_id"))
users = table(
    "users",
    column("id"),
    column("email"),
    column("first_name"),
    column("last_name"),
    column("has_seen_tour"),
    column("can_become_admin"),
    column("admin_expiry"),
)
roles = table(
    "roles",
    column("id"),
    column("name"),
    column("scope"),
    column("prototype"),
    column("description"),
    column("permissions"),
)
assignments = table(
    "role_assignments_global",
    column("id"),
    column("identity_id"),
    column("role_id"),
    column("decision"),
)
elevations = table(
    "admin_elevations", column("id"), column("user_id"), column("expiry")
)

pytestmark = pytest.mark.commits


def test_upgrade__keeps_only_the_system_account_as_permanent_admin():
    now = datetime.now(UTC).replace(tzinfo=None)
    with before_migration(REVISION), engine.begin() as connection:
        _seed_admins(connection, now)

    with engine.begin() as connection:
        rows = connection.execute(
            select(users.c.email, elevations.c.expiry).join_from(
                elevations, users, users.c.id == elevations.c.user_id
            )
        ).all()

    assert rows == [(SYSTEM_ACCOUNT, None)]


def test_upgrade__finds_the_system_account_by_external_id():
    now = datetime.now(UTC).replace(tzinfo=None)
    with before_migration(REVISION), engine.begin() as connection:
        _seed_admins(connection, now)
        connection.execute(
            users.update()
            .where(users.c.email == SYSTEM_ACCOUNT)
            .values(email="renamed@x.com")
        )

    with engine.begin() as connection:
        permanent = connection.scalars(
            select(identities.c.external_id)
            .join_from(elevations, identities, identities.c.id == elevations.c.user_id)
            .where(elevations.c.expiry.is_(None))
        ).all()

    assert permanent == [SYSTEM_ACCOUNT_EXTERNAL_ID]


def test_downgrade__gives_permanent_admins_the_admin_role():
    now = datetime.now(UTC).replace(tzinfo=None)
    with before_migration(REVISION), engine.begin() as connection:
        _seed_admins(connection, now)
        permanent = _insert_user(connection, uuid4(), "permanent@x.com")
    with engine.begin() as connection:
        _give_system_account_another_global_role(connection)
        _give_another_global_role(connection, permanent)
        connection.execute(
            insert(elevations).values(id=uuid4(), user_id=permanent, expiry=None)
        )

    with before_migration(REVISION), engine.begin() as connection:
        system_account_roles = connection.execute(
            select(assignments.c.role_id, assignments.c.decision)
            .join_from(assignments, users, users.c.id == assignments.c.identity_id)
            .where(users.c.email == SYSTEM_ACCOUNT)
        ).all()
        permanent_roles = connection.execute(
            select(assignments.c.role_id, assignments.c.decision).where(
                assignments.c.identity_id == permanent
            )
        ).all()

    assert system_account_roles == [(ADMIN_ROLE_ID, "APPROVED")]
    assert permanent_roles == [(ADMIN_ROLE_ID, "APPROVED")]


def _seed_admins(connection, now):
    connection.execute(
        pg_insert(roles)
        .values(
            id=ADMIN_ROLE_ID,
            name="Admin",
            scope="global",
            prototype=3,
            description="",
            permissions=[],
        )
        .on_conflict_do_nothing(index_elements=["id"])
    )
    if not connection.scalar(select(users.c.id).where(users.c.email == SYSTEM_ACCOUNT)):
        _insert_user(
            connection,
            uuid4(),
            SYSTEM_ACCOUNT,
            eligible=True,
            external_id=SYSTEM_ACCOUNT_EXTERNAL_ID,
        )
    _insert_user(connection, uuid4(), "active@x.com", now + timedelta(minutes=5))
    _insert_user(connection, uuid4(), "expired@x.com", now - timedelta(minutes=5))
    _insert_user(connection, uuid4(), "far@x.com", now + timedelta(days=30))
    assigned = _insert_user(connection, uuid4(), "assigned@x.com")
    connection.execute(
        insert(assignments).values(
            id=uuid4(),
            identity_id=assigned,
            role_id=ADMIN_ROLE_ID,
            decision="APPROVED",
        )
    )


def _give_another_global_role(connection, identity_id):
    role = uuid4()
    connection.execute(
        insert(roles).values(
            id=role,
            name=f"Other {role}",
            scope="global",
            prototype=0,
            description="",
            permissions=[],
        )
    )
    connection.execute(
        insert(assignments).values(
            id=uuid4(), identity_id=identity_id, role_id=role, decision="APPROVED"
        )
    )


def _give_system_account_another_global_role(connection):
    system_account = connection.scalar(
        select(users.c.id).where(users.c.email == SYSTEM_ACCOUNT)
    )
    other_role = uuid4()
    connection.execute(
        delete(assignments).where(assignments.c.identity_id == system_account)
    )
    connection.execute(
        insert(roles).values(
            id=other_role,
            name="Other",
            scope="global",
            prototype=0,
            description="",
            permissions=[],
        )
    )
    connection.execute(
        insert(assignments).values(
            id=uuid4(),
            identity_id=system_account,
            role_id=other_role,
            decision="APPROVED",
        )
    )


def _insert_user(
    connection, user_id, email, admin_expiry=None, *, eligible=False, external_id=None
):
    connection.execute(
        insert(identities).values(
            id=user_id, type="user", external_id=external_id or email
        )
    )
    connection.execute(
        insert(users).values(
            id=user_id,
            email=email,
            first_name="",
            last_name="",
            has_seen_tour=False,
            can_become_admin=eligible,
            admin_expiry=admin_expiry,
        )
    )
    return user_id
