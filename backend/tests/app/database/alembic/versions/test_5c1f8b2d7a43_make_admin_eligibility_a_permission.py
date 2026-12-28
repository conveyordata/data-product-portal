from uuid import UUID, uuid4

import pytest
from sqlalchemy import column, delete, func, insert, select, table

from tests import engine
from tests.migration_util import before_migration

REVISION = "5c1f8b2d7a43"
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

pytestmark = pytest.mark.commits


def test_upgrade__makes_everyone_eligible_a_platform_admin():
    with before_migration(REVISION), engine.begin() as connection:
        system_account = _insert_user(
            connection,
            uuid4(),
            "systemaccount@noreply.com",
            eligible=True,
            external_id="systemaccount_bot",
        )
        assigned = _insert_user(connection, uuid4(), "assigned@x.com")
        _assign(connection, assigned, ADMIN_ROLE_ID)
        group_member = _seed_admin_group_member(connection)
        flagged = _insert_user(connection, uuid4(), "flagged@x.com", eligible=True)
        other = _insert_user(connection, uuid4(), "other@x.com")

    with engine.begin() as connection:
        members = set(
            connection.scalars(
                select(memberships.c.member_identity_id).where(
                    memberships.c.group_id == PLATFORM_ADMINS
                )
            )
        )
        admin_role = connection.execute(
            select(roles.c.name, roles.c.prototype, roles.c.permissions).where(
                roles.c.id == ADMIN_ROLE_ID
            )
        ).one()
        admin_holders = set(
            connection.scalars(
                select(assignments.c.identity_id).where(
                    assignments.c.role_id == ADMIN_ROLE_ID
                )
            )
        )
        platform_admins = connection.scalar(select(PLATFORM_ADMINS))

    assert {assigned, group_member, flagged} <= members
    assert other not in members
    assert system_account not in members
    assert tuple(admin_role) == ("Admin", 0, [BECOME_ADMIN])
    assert admin_holders == {platform_admins}


def test_upgrade__reuses_an_existing_platform_admins_group():
    group, member, other_role = uuid4(), uuid4(), uuid4()
    with before_migration(REVISION), engine.begin() as connection:
        _insert_group(connection, group, "portal-platform-admins")
        _insert_role(connection, other_role, "Other")
        _assign(connection, group, other_role)
        _insert_user(connection, member, "member@x.com")
        connection.execute(
            insert(memberships).values(group_id=group, member_identity_id=member)
        )

    with engine.begin() as connection:
        group_roles = list(
            connection.scalars(
                select(assignments.c.role_id).where(assignments.c.identity_id == group)
            )
        )
        members = list(
            connection.scalars(
                select(memberships.c.member_identity_id).where(
                    memberships.c.group_id == group
                )
            )
        )

    assert group_roles == [ADMIN_ROLE_ID]
    assert members == [member]


def test_upgrade__finds_the_admin_role_by_prototype():
    other_admin_role, holder = uuid4(), uuid4()
    with before_migration(REVISION), engine.begin() as connection:
        connection.execute(
            delete(assignments).where(assignments.c.role_id == ADMIN_ROLE_ID)
        )
        connection.execute(delete(roles).where(roles.c.id == ADMIN_ROLE_ID))
        _insert_role(connection, other_admin_role, "Admin", prototype=3)
        _insert_user(connection, holder, "holder@x.com")
        _assign(connection, holder, other_admin_role)

    with engine.begin() as connection:
        members = set(
            connection.scalars(
                select(memberships.c.member_identity_id).where(
                    memberships.c.group_id == PLATFORM_ADMINS
                )
            )
        )
        remaining = connection.scalar(select(roles.c.id).where(roles.c.prototype == 3))
        group_role = connection.scalar(
            select(assignments.c.role_id).where(
                assignments.c.identity_id == PLATFORM_ADMINS
            )
        )

    assert holder in members
    assert remaining is None
    assert group_role == other_admin_role


def test_downgrade__restores_eligibility_and_the_admin_role():
    with before_migration(REVISION), engine.begin() as connection:
        assigned = _insert_user(connection, uuid4(), "assigned@x.com")
        _assign(connection, assigned, ADMIN_ROLE_ID)
        group_member = _seed_admin_group_member(connection)
        direct = _insert_user(connection, uuid4(), "direct@x.com")
    own_role = uuid4()
    with engine.begin() as connection:
        _insert_role(connection, own_role, "Own", permissions=[101, BECOME_ADMIN])
        _assign(connection, direct, own_role)

    with before_migration(REVISION), engine.begin() as connection:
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
        admin_role = connection.execute(
            select(roles.c.name, roles.c.prototype, roles.c.permissions).where(
                roles.c.id == ADMIN_ROLE_ID
            )
        ).one()

    assert flags == {assigned: True, group_member: True, direct: True}
    assert own_permissions == [101]
    assert platform_admins is not None
    assert platform_admins_roles == 0
    assert tuple(admin_role) == ("Admin", 3, [])


def test_downgrade__keeps_everyone_eligible_when_the_everyone_role_may_become_admin():
    with before_migration(REVISION), engine.begin() as connection:
        user = _insert_user(connection, uuid4(), "everyone@x.com")
    with engine.begin() as connection:
        connection.execute(
            roles.update()
            .where(roles.c.prototype == 1, roles.c.scope == "global")
            .values(permissions=func.array_append(roles.c.permissions, BECOME_ADMIN))
        )

    with before_migration(REVISION), engine.begin() as connection:
        eligible = connection.scalar(
            select(users.c.can_become_admin).where(users.c.id == user)
        )

    assert eligible is True


def test_downgrade__renames_a_custom_global_admin_role():
    custom = uuid4()
    with before_migration(REVISION):
        pass
    with engine.begin() as connection:
        connection.execute(
            roles.update().where(roles.c.id == ADMIN_ROLE_ID).values(name="Renamed")
        )
        _insert_role(connection, custom, "Admin", permissions=[101])
        _insert_role(connection, uuid4(), "Admin (custom)")

    with before_migration(REVISION), engine.begin() as connection:
        names = dict(
            connection.execute(
                select(roles.c.id, roles.c.name).where(
                    roles.c.id.in_([custom, ADMIN_ROLE_ID])
                )
            ).all()
        )

    assert names == {custom: f"Admin ({custom})", ADMIN_ROLE_ID: "Admin"}


def _seed_admin_group_member(connection):
    group, member = uuid4(), uuid4()
    _insert_group(connection, group, str(group))
    _insert_user(connection, member, "group-member@x.com")
    connection.execute(
        insert(memberships).values(group_id=group, member_identity_id=member)
    )
    _assign(connection, group, ADMIN_ROLE_ID)
    return member


def _insert_group(connection, group_id, external_id):
    connection.execute(
        insert(identities).values(id=group_id, type="group", external_id=external_id)
    )
    connection.execute(insert(groups).values(id=group_id, display_name="Group"))


def _insert_role(connection, role_id, name, *, prototype=0, permissions=()):
    connection.execute(
        insert(roles).values(
            id=role_id,
            name=name,
            scope="global",
            prototype=prototype,
            description="",
            permissions=list(permissions),
        )
    )


def _assign(connection, identity_id, role_id):
    connection.execute(
        insert(assignments).values(
            id=uuid4(), identity_id=identity_id, role_id=role_id, decision="APPROVED"
        )
    )


def _insert_user(connection, user_id, email, *, eligible=False, external_id=None):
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
        )
    )
    return user_id
