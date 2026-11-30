from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import column, delete, insert, select, table
from sqlalchemy.dialects.postgresql import insert as pg_insert

from tests import engine
from tests.migration_util import before_migration

REVISION = "0e3a7c5d9b21"
SYSTEM_ACCOUNT = "systemaccount@noreply.com"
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
elevations = table("admin_elevations", column("user_id"), column("expiry"))
groups = table("groups", column("id"), column("display_name"))
memberships = table(
    "group_memberships", column("group_id"), column("member_identity_id")
)

pytestmark = pytest.mark.commits


def test_upgrade__moves_admins_to_elevations():
    now = datetime.now(UTC).replace(tzinfo=None)
    with before_migration(REVISION), engine.begin() as connection:
        active, assigned = _seed_admins(connection, now)
        group_member = _seed_admin_group_member(connection)

    with engine.begin() as connection:
        rows = connection.execute(
            select(users.c.email, elevations.c.expiry).join_from(
                elevations, users, users.c.id == elevations.c.user_id
            )
        ).all()
        assigned_can_become_admin = connection.scalar(
            select(users.c.can_become_admin).where(users.c.id == assigned)
        )
        group_member_can_become_admin = connection.scalar(
            select(users.c.can_become_admin).where(users.c.id == group_member)
        )

    expiry = dict(rows)
    assert set(expiry) == {SYSTEM_ACCOUNT, "active@x.com", "far@x.com"}
    assert expiry[SYSTEM_ACCOUNT] is None
    assert expiry["active@x.com"] == now + timedelta(minutes=5)
    assert now < expiry["far@x.com"] <= now + timedelta(hours=1, minutes=1)
    assert assigned_can_become_admin is True
    assert group_member_can_become_admin is True


def test_downgrade__restores_admin_state():
    now = datetime.now(UTC).replace(tzinfo=None)
    with before_migration(REVISION), engine.begin() as connection:
        active, assigned = _seed_admins(connection, now)
        group_member = _seed_admin_group_member(connection)
    with engine.begin() as connection:
        _give_system_account_another_global_role(connection)

    with before_migration(REVISION), engine.begin() as connection:
        active_expiry = connection.scalar(
            select(users.c.admin_expiry).where(users.c.id == active)
        )
        system_account_decision = connection.scalar(
            select(assignments.c.decision)
            .join_from(assignments, users, users.c.id == assignments.c.identity_id)
            .where(
                users.c.email == SYSTEM_ACCOUNT,
                assignments.c.role_id == ADMIN_ROLE_ID,
            )
        )
        assigned_can_become_admin = connection.scalar(
            select(users.c.can_become_admin).where(users.c.id == assigned)
        )
        group_member_can_become_admin = connection.scalar(
            select(users.c.can_become_admin).where(users.c.id == group_member)
        )

    assert active_expiry == now + timedelta(minutes=5)
    assert system_account_decision == "APPROVED"
    assert assigned_can_become_admin is False
    assert group_member_can_become_admin is False


def _seed_admins(connection, now):
    active, assigned = uuid4(), uuid4()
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
        _insert_user(connection, uuid4(), SYSTEM_ACCOUNT)
    _insert_user(connection, active, "active@x.com", now + timedelta(minutes=5))
    _insert_user(connection, uuid4(), "expired@x.com", now - timedelta(minutes=5))
    _insert_user(connection, uuid4(), "far@x.com", now + timedelta(days=30))
    _insert_user(connection, assigned, "assigned@x.com")
    connection.execute(
        insert(assignments).values(
            id=uuid4(),
            identity_id=assigned,
            role_id=ADMIN_ROLE_ID,
            decision="APPROVED",
        )
    )
    return active, assigned


def _seed_admin_group_member(connection):
    group, member = uuid4(), uuid4()
    connection.execute(
        insert(identities).values(id=group, type="group", external_id=str(group))
    )
    connection.execute(insert(groups).values(id=group, display_name="Admins"))
    _insert_user(connection, member, "group-member@x.com")
    connection.execute(
        insert(memberships).values(group_id=group, member_identity_id=member)
    )
    connection.execute(
        insert(assignments).values(
            id=uuid4(), identity_id=group, role_id=ADMIN_ROLE_ID, decision="APPROVED"
        )
    )
    return member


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


def _insert_user(connection, user_id, email, admin_expiry=None):
    connection.execute(
        insert(identities).values(id=user_id, type="user", external_id=email)
    )
    connection.execute(
        insert(users).values(
            id=user_id,
            email=email,
            first_name="",
            last_name="",
            has_seen_tour=False,
            can_become_admin=False,
            admin_expiry=admin_expiry,
        )
    )
