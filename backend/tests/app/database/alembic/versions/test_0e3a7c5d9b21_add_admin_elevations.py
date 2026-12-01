from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import column, delete, func, insert, select, table
from sqlalchemy.dialects.postgresql import insert as pg_insert

from tests import engine
from tests.migration_util import before_migration

REVISION = "0e3a7c5d9b21"
SYSTEM_ACCOUNT = "systemaccount@noreply.com"
SYSTEM_ACCOUNT_EXTERNAL_ID = "systemaccount_bot"
ADMIN_ROLE_ID = UUID(int=0)
BECOME_ADMIN = 116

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

PLATFORM_ADMINS = (
    select(identities.c.id)
    .where(
        identities.c.type == "group",
        identities.c.external_id == "portal-platform-admins",
    )
    .scalar_subquery()
)
CAN_BECOME_ADMIN = (
    select(roles.c.id)
    .where(roles.c.name == "Can become admin", roles.c.scope == "global")
    .scalar_subquery()
)

pytestmark = pytest.mark.commits


def test_upgrade__moves_admins_to_elevations_and_platform_admins():
    now = datetime.now(UTC).replace(tzinfo=None)
    with before_migration(REVISION), engine.begin() as connection:
        _, assigned = _seed_admins(connection, now)
        group_member = _seed_admin_group_member(connection)
        flagged = _insert_user(connection, uuid4(), "flagged@x.com", eligible=True)
        other = _insert_user(connection, uuid4(), "other@x.com")

    with engine.begin() as connection:
        rows = connection.execute(
            select(users.c.email, elevations.c.expiry).join_from(
                elevations, users, users.c.id == elevations.c.user_id
            )
        ).all()
        members = set(
            connection.scalars(
                select(memberships.c.member_identity_id).where(
                    memberships.c.group_id == PLATFORM_ADMINS
                )
            )
        )
        system_account = connection.scalar(
            select(users.c.id).where(users.c.email == SYSTEM_ACCOUNT)
        )
        group_roles = set(
            connection.scalars(
                select(assignments.c.role_id).where(
                    assignments.c.identity_id == PLATFORM_ADMINS
                )
            )
        )
        can_become_admin = connection.scalar(select(CAN_BECOME_ADMIN))
        permissions = connection.scalar(
            select(roles.c.permissions).where(roles.c.id == can_become_admin)
        )
        admin_role = connection.scalar(
            select(roles.c.id).where(roles.c.id == ADMIN_ROLE_ID)
        )

    assert rows == [(SYSTEM_ACCOUNT, None)]
    assert {assigned, group_member, flagged} <= members
    assert other not in members
    assert system_account not in members
    assert group_roles == {can_become_admin}
    assert permissions == [BECOME_ADMIN]
    assert admin_role is None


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


def test_upgrade__refuses_an_existing_can_become_admin_role():
    with (
        pytest.raises(RuntimeError, match="Can become admin"),
        before_migration(REVISION),
        engine.begin() as connection,
    ):
        connection.execute(
            insert(roles).values(
                id=uuid4(),
                name="Can become admin",
                scope="global",
                prototype=0,
                description="",
                permissions=[],
            )
        )

    with before_migration(REVISION), engine.begin() as connection:
        connection.execute(delete(roles).where(roles.c.name == "Can become admin"))


def test_upgrade__replaces_the_global_role_of_an_existing_platform_admins_group():
    group, other_role = uuid4(), uuid4()
    with before_migration(REVISION), engine.begin() as connection:
        connection.execute(
            insert(identities).values(
                id=group, type="group", external_id="portal-platform-admins"
            )
        )
        connection.execute(insert(groups).values(id=group, display_name="Synced"))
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
                id=uuid4(), identity_id=group, role_id=other_role, decision="APPROVED"
            )
        )

    with engine.begin() as connection:
        group_roles = list(
            connection.scalars(
                select(assignments.c.role_id).where(assignments.c.identity_id == group)
            )
        )
        can_become_admin = connection.scalar(select(CAN_BECOME_ADMIN))

    assert group_roles == [can_become_admin]


def test_upgrade__keeps_the_members_of_an_existing_platform_admins_group():
    group, member = uuid4(), uuid4()
    with before_migration(REVISION), engine.begin() as connection:
        connection.execute(
            insert(identities).values(
                id=group, type="group", external_id="portal-platform-admins"
            )
        )
        connection.execute(insert(groups).values(id=group, display_name="Synced"))
        _insert_user(connection, member, "member@x.com", eligible=True)
        connection.execute(
            insert(memberships).values(group_id=group, member_identity_id=member)
        )

    with engine.begin() as connection:
        members = list(
            connection.scalars(
                select(memberships.c.member_identity_id).where(
                    memberships.c.group_id == group
                )
            )
        )

    assert members == [member]


def test_upgrade__runs_again_after_a_downgrade():
    with before_migration(REVISION):
        pass
    with before_migration(REVISION):
        pass

    with engine.begin() as connection:
        group_roles = list(
            connection.scalars(
                select(assignments.c.role_id).where(
                    assignments.c.identity_id == PLATFORM_ADMINS
                )
            )
        )
        can_become_admin = connection.scalar(select(CAN_BECOME_ADMIN))

    assert group_roles == [can_become_admin]


def test_upgrade__finds_the_admin_role_by_prototype():
    other_admin_role, holder = uuid4(), uuid4()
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
        connection.execute(
            insert(assignments).values(
                id=uuid4(),
                identity_id=holder,
                role_id=other_admin_role,
                decision="APPROVED",
            )
        )

    with engine.begin() as connection:
        members = set(
            connection.scalars(
                select(memberships.c.member_identity_id).where(
                    memberships.c.group_id == PLATFORM_ADMINS
                )
            )
        )
        remaining = connection.scalar(select(roles.c.id).where(roles.c.prototype == 3))

    assert holder in members
    assert remaining is None


def test_downgrade__restores_admin_state():
    now = datetime.now(UTC).replace(tzinfo=None)
    with before_migration(REVISION), engine.begin() as connection:
        _, assigned = _seed_admins(connection, now)
        group_member = _seed_admin_group_member(connection)
        direct = _insert_user(connection, uuid4(), "direct@x.com")
        permanent = _insert_user(connection, uuid4(), "permanent@x.com")
    with engine.begin() as connection:
        _give_system_account_another_global_role(connection)
        _give_another_global_role(connection, permanent)
        connection.execute(
            insert(elevations).values(id=uuid4(), user_id=permanent, expiry=None)
        )
        own_role = uuid4()
        connection.execute(
            insert(roles).values(
                id=own_role,
                name="Own",
                scope="global",
                prototype=0,
                description="",
                permissions=[101, BECOME_ADMIN],
            )
        )
        connection.execute(
            insert(assignments).values(
                id=uuid4(), identity_id=direct, role_id=own_role, decision="APPROVED"
            )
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
        flags = dict(
            connection.execute(
                select(users.c.id, users.c.can_become_admin).where(
                    users.c.id.in_([assigned, group_member, direct])
                )
            ).all()
        )
        own_permissions = connection.scalar(
            select(roles.c.permissions).where(roles.c.id == own_role)
        )
        platform_admins = connection.scalar(
            select(groups.c.id).where(groups.c.id == PLATFORM_ADMINS)
        )
        platform_admins_roles = connection.scalar(
            select(func.count()).where(assignments.c.identity_id == PLATFORM_ADMINS)
        )
        can_become_admin = connection.scalar(select(CAN_BECOME_ADMIN))

    assert system_account_roles == [(ADMIN_ROLE_ID, "APPROVED")]
    assert permanent_roles == [(ADMIN_ROLE_ID, "APPROVED")]
    assert flags == {assigned: True, group_member: True, direct: True}
    assert own_permissions == [101]
    assert platform_admins is not None
    assert platform_admins_roles == 0
    assert can_become_admin is None


def test_downgrade__keeps_everyone_eligible_when_the_everyone_role_may_become_admin():
    with before_migration(REVISION), engine.begin() as connection:
        user = _insert_user(connection, uuid4(), "everyone@x.com")
    with engine.begin() as connection:
        everyone = select(roles.c.id).where(
            roles.c.prototype == 1, roles.c.scope == "global"
        )
        if connection.scalar(everyone) is None:
            connection.execute(
                insert(roles).values(
                    id=uuid4(),
                    name="Everyone",
                    scope="global",
                    prototype=1,
                    description="",
                    permissions=[],
                )
            )
        connection.execute(
            roles.update()
            .where(roles.c.prototype == 1, roles.c.scope == "global")
            .values(permissions=[BECOME_ADMIN])
        )

    with before_migration(REVISION), engine.begin() as connection:
        eligible = connection.scalar(
            select(users.c.can_become_admin).where(users.c.id == user)
        )

    assert eligible is True


def test_downgrade__renames_a_custom_global_admin_role():
    with before_migration(REVISION), engine.begin() as connection:
        _seed_admins(connection, datetime.now(UTC).replace(tzinfo=None))
    custom = uuid4()
    with engine.begin() as connection:
        connection.execute(
            insert(roles).values(
                id=custom,
                name="Admin",
                scope="global",
                prototype=0,
                description="",
                permissions=[101],
            )
        )

    with before_migration(REVISION), engine.begin() as connection:
        names = dict(
            connection.execute(
                select(roles.c.id, roles.c.name).where(
                    roles.c.id.in_([custom, ADMIN_ROLE_ID])
                )
            ).all()
        )

    assert names == {custom: "Admin (custom)", ADMIN_ROLE_ID: "Admin"}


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
