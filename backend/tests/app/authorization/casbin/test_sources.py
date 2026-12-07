from uuid import uuid4

import pytest

from app.authorization.casbin.rules import (
    GlobalRole,
    Permission,
    ResourceRole,
    RuleFilter,
)
from app.authorization.casbin.sources import (
    EVERYONE,
    NAMED_IN,
    SOURCES,
    all_rules,
    filters_naming,
)
from app.authorization.roles.model import Role
from app.configuration.tags.model import Tag
from app.users.model import User
from tests.factories import (
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    RoleFactory,
    UserFactory,
)


class TestSources:
    def test_all_rules__every_query_selects_the_fields_of_its_kind(self):
        for kind, queries in SOURCES.items():
            for query in queries:
                assert set(query.selected_columns.keys()) == set(kind._fields), kind

    def test_all_rules__fills_each_field_from_the_column_of_its_name(self, session):
        user, role, data_product = UserFactory(), RoleFactory(), DataProductFactory()
        DataProductRoleAssignmentFactory(
            data_product_id=data_product.id, identity_id=user.id, role_id=role.id
        )

        assert ResourceRole(user.id, role.id, data_product.id) in all_rules(session)

    def test_filters_naming__every_named_field_is_a_field_of_its_kind(self):
        for model, named in NAMED_IN.items():
            for entry in named:
                kind, field = entry[:2]
                assert field in kind._fields, model.__name__

    def test_filters_naming__finds_the_fields_of_a_subclass(self):
        id_ = uuid4()

        assert filters_naming(User, id_) == [
            RuleFilter(ResourceRole, "identity", str(id_)),
            RuleFilter(GlobalRole, "identity", str(id_)),
        ]

    def test_filters_naming__a_role_also_names_the_everyone_role_once(self):
        first, second = uuid4(), uuid4()

        assert filters_naming(Role, first, second) == [
            RuleFilter(Permission, "role", str(first)),
            RuleFilter(Permission, "role", EVERYONE),
            RuleFilter(Permission, "role", str(second)),
        ]

    def test_filters_naming__refuses_a_model_no_rule_names(self):
        with pytest.raises(TypeError, match="Tag"):
            filters_naming(Tag, uuid4())  # type: ignore[arg-type]
