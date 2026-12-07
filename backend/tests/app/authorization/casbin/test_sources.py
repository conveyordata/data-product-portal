from app.authorization.casbin.sources import _KINDS, _NAMED_IN, _SOURCES


class TestSources:
    def test_rules_in__every_source_selects_the_fields_of_its_kind_in_order(self):
        for name, source in _SOURCES.items():
            columns = source.query.selected_columns.keys()
            assert columns == list(source.kind._fields), name

    def test_scopes_naming__every_named_field_is_a_field_of_some_kind(self):
        fields = {f for kind in _KINDS for f in kind._fields}
        for model, named in _NAMED_IN.items():
            assert named <= fields, model.__name__
