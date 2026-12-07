from uuid import uuid4

from app.authorization.casbin.rules import Filter, GlobalRole, Permission, ResourceRole
from app.authorization.casbin.sources import EVERYONE, NAMED_IN, SOURCES, filters_naming
from app.authorization.roles.model import Role
from app.users.model import User


class TestSources:
    def test_sources__every_query_selects_the_fields_of_its_kind_in_order(self):
        for kind, queries in SOURCES.items():
            for query in queries:
                assert query.selected_columns.keys() == list(kind._fields), kind

    def test_named_in__every_named_field_is_a_field_of_its_kind(self):
        for model, named in NAMED_IN.items():
            for kind, field in named:
                assert field in kind._fields, model.__name__

    def test_filters_naming__finds_the_fields_of_a_subclass(self):
        id_ = uuid4()

        assert filters_naming(User, id_) == [
            Filter(ResourceRole, "identity", str(id_)),
            Filter(GlobalRole, "identity", str(id_)),
        ]

    def test_filters_naming__a_role_also_names_the_everyone_role(self):
        id_ = uuid4()

        assert filters_naming(Role, id_) == [
            Filter(Permission, "role", str(id_)),
            Filter(Permission, "role", EVERYONE),
        ]
