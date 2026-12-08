from uuid import uuid4

import pytest

from app.authorization.casbin import sources
from app.authorization.casbin.rules import (
    EVERYONE,
    DomainRole,
    GlobalRole,
    Permission,
    ResourceRole,
    RuleFilter,
)
from app.authorization.casbin.sources import (
    INVALIDATES,
    all_rules,
    filters_for,
    invalidated_by,
    rules_in,
)
from app.authorization.roles.model import Role
from app.configuration.tags.model import Tag
from app.groups.model import Group, GroupMembership
from app.identities.model import Identity
from app.users.model import User
from tests.factories import (
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    RoleFactory,
    UserFactory,
)


class TestSources:
    def test_rules_in__runs_every_query_with_the_filters_of_each_row(self, session):
        rows = [_row_with_random_ids(model) for model in INVALIDATES]

        rules = rules_in(session, filters_for(invalidated_by(*rows)))

        assert {rule[0] for rule in rules} <= {EVERYONE}

    def test_all_rules__fills_each_field_from_the_column_of_its_name(self, session):
        user, role, data_product = UserFactory(), RoleFactory(), DataProductFactory()
        DataProductRoleAssignmentFactory(
            data_product_id=data_product.id, identity_id=user.id, role_id=role.id
        )

        assert ResourceRole(user.id, role.id, data_product.id) in all_rules(session)

    def test_all_rules__skips_an_approved_assignment_without_a_role(self, session):
        user, data_product = UserFactory(), DataProductFactory()
        DataProductRoleAssignmentFactory(
            data_product_id=data_product.id, identity_id=user.id, role_id=None
        )

        assert not any(
            isinstance(rule, ResourceRole) and str(rule.identity) == str(user.id)
            for rule in all_rules(session)
        )

    def test_filters_for__finds_the_entry_of_a_subclass(self):
        id_ = uuid4()

        assert filters_for(invalidated_by(User(id=id_))) == [
            RuleFilter(ResourceRole, "identity", str(id_)),
            RuleFilter(DomainRole, "identity", str(id_)),
            RuleFilter(GlobalRole, "identity", str(id_)),
        ]

    def test_filters_for__a_role_also_names_the_everyone_role_once(self):
        first, second = uuid4(), uuid4()

        assert filters_for(invalidated_by(Role(id=first), Role(id=second))) == [
            RuleFilter(Permission, "role", str(first)),
            RuleFilter(Permission, "role", EVERYONE),
            RuleFilter(Permission, "role", str(second)),
        ]

    def test_filters_for__names_the_members_of_up_to_50_memberships(self):
        group_id = uuid4()
        members = [uuid4() for _ in range(50)]

        filters = filters_for(invalidated_by(*_memberships(group_id, members)))

        assert filters == filters_for(invalidated_by(*(User(id=m) for m in members)))

    def test_filters_for__names_the_group_of_more_than_50_memberships(self):
        group_id = uuid4()
        members = [uuid4() for _ in range(51)]

        filters = filters_for(
            invalidated_by(*_memberships(group_id, members[:25]))
            + invalidated_by(*_memberships(group_id, members[25:]))
        )

        assert filters == filters_for(invalidated_by(Group(id=group_id)))

    def test_invalidated_by__refuses_a_row_no_rule_stands_for(self):
        with pytest.raises(TypeError, match="No Casbin rule stands for a Tag"):
            invalidated_by(Tag())

    def test_check_every_source_is_invalidated__refuses_a_missing_table(
        self, monkeypatch
    ):
        monkeypatch.setattr(
            sources,
            "INVALIDATES",
            {m: i for m, i in INVALIDATES.items() if m is not GroupMembership},
        )

        with pytest.raises(ValueError, match="group_memberships"):
            sources._check_every_source_is_invalidated()


def _row_with_random_ids(model):
    concrete = User if model is Identity else model
    scopes = [scope for scope in INVALIDATES[model] if scope is not None]
    return concrete(**{scope.id.key: uuid4() for scope in scopes})


def _memberships(group_id, member_ids):
    return [
        GroupMembership(group_id=group_id, member_identity_id=member_id)
        for member_id in member_ids
    ]
