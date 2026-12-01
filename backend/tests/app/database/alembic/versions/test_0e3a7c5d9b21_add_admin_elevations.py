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
groups = table("groups", column("id"), column("display_name"))
memberships = table(
    "group_memberships", column("group_id"), column("member_identity_id")
)

pytestmark = pytest.mark.commits


def test_upgrade__keeps_only_the_system_account_admin_and_makes_admins_eligible():
    now = datetime.now(UTC).replace(tzinfo=None)
    with before_migration(REVISION), engine.begin() as connection:
        active, assigned = _seed_admins(connection, now)
        group_member = _seed_admin_group_member(connection)
        other = _insert_user(connection, uuid4(), "other@x.com")

    with engine.begin() as connection:
        rows = connection.execute(
            select(users.c.email, elevations.c.expiry).join_from(
                elevations, users, users.c.id == elevations.c.user_id
            )
        ).all()
        flags = dict(
            connection.execute(
                select(users.c.id, users.c.can_become_admin).where(
                    users.c.id.in_([active, assigned, group_member, other])
                )
            ).all()
        )

    assert rows == [(SYSTEM_ACCOUNT, None)]
    assert flags == {
        active: False,
        assigned: True,
        group_member: True,
        other: False,
    }


def test_upgrade_and_downgrade__find_the_admin_role_by_prototype():
    other_admin_role, holder, permanent = uuid4(), uuid4(), uuid4()
    with before_migration(REVISION), engine.begin() as connection:
        connection.execute(
            delete(assignments).where(assignments.c.role_id == ADMIN_ROLE_ID)
        )
        connection.execute(delete(roles).where(roles.c.id == ADMIN_ROLE_ID))
        connection.execute(
            insert(roles).values(
                id=other_admin_role,
                name="Admin",
                scope="global",
                prototype=3,
                description="",
                permissions=[],
            )
        )
        _insert_user(connection, holder, "holder@x.com")
        _insert_user(connection, permanent, "permanent@x.com")
        connection.execute(
            insert(assignments).values(
                id=uuid4(),
                identity_id=holder,
                role_id=other_admin_role,
                decision="APPROVED",
            )
        )

    with engine.begin() as connection:
        eligible = connection.scalar(
            select(users.c.can_become_admin).where(users.c.id == holder)
        )
        connection.execute(
            insert(elevations).values(id=uuid4(), user_id=permanent, expiry=None)
        )

    with before_migration(REVISION), engine.begin() as connection:
        permanent_roles = list(
            connection.scalars(
                select(assignments.c.role_id).where(
                    assignments.c.identity_id == permanent
                )
            )
        )

    with engine.begin() as connection:
        connection.execute(
            delete(assignments).where(assignments.c.role_id == other_admin_role)
        )
        connection.execute(delete(roles).where(roles.c.id == other_admin_role))
        _insert_admin_role(connection)

    assert eligible is True
    assert permanent_roles == [other_admin_role]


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


def test_upgrade__runs_again_after_a_downgrade():
    with before_migration(REVISION), engine.begin() as connection:
        _insert_user(
            connection,
            uuid4(),
            SYSTEM_ACCOUNT,
            external_id=SYSTEM_ACCOUNT_EXTERNAL_ID,
        )
    with before_migration(REVISION):
        pass

    with engine.begin() as connection:
        rows = connection.execute(
            select(users.c.email, elevations.c.expiry).join_from(
                elevations, users, users.c.id == elevations.c.user_id
            )
        ).all()

    assert rows == [(SYSTEM_ACCOUNT, None)]


def test_downgrade__makes_permanent_admins_hold_only_the_admin_role():
    with before_migration(REVISION), engine.begin() as connection:
        _seed_admins(connection, datetime.now(UTC).replace(tzinfo=None))
        permanent = _insert_user(connection, uuid4(), "permanent@x.com")
    with engine.begin() as connection:
        _give_system_account_another_global_role(connection)
        _give_another_global_role(connection, permanent)
        connection.execute(
            insert(elevations).values(id=uuid4(), user_id=permanent, expiry=None)
        )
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


def test_downgrade__removes_the_admin_role_from_former_holders():
    with before_migration(REVISION), engine.begin() as connection:
        _seed_admins(connection, datetime.now(UTC).replace(tzinfo=None))
        _seed_admin_group_member(connection)

    with before_migration(REVISION), engine.begin() as connection:
        admin_holders = connection.scalars(
            select(identities.c.external_id)
            .join_from(
                assignments, identities, identities.c.id == assignments.c.identity_id
            )
            .where(assignments.c.role_id == ADMIN_ROLE_ID)
        ).all()

    assert admin_holders == [SYSTEM_ACCOUNT_EXTERNAL_ID]


def _insert_admin_role(connection):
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


def _seed_admins(connection, now):
    active, assigned = uuid4(), uuid4()
    _insert_admin_role(connection)
    if not connection.scalar(select(users.c.id).where(users.c.email == SYSTEM_ACCOUNT)):
        _insert_user(
            connection,
            uuid4(),
            SYSTEM_ACCOUNT,
            eligible=True,
            external_id=SYSTEM_ACCOUNT_EXTERNAL_ID,
        )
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
    connection.execute(
        delete(assignments).where(assignments.c.identity_id == system_account)
    )
    _give_another_global_role(connection, system_account)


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
