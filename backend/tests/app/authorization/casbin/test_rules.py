import pytest

from app.authorization.casbin.rules import DomainRole, ResourceRole, RuleFilter


class TestRuleFilter:
    def test_rule_filter__refuses_a_field_its_kind_does_not_have(self):
        with pytest.raises(ValueError, match="ResourceRole has no field 'idenity'"):
            RuleFilter(ResourceRole, "idenity", "x")


class TestRule:
    def test_eq__rules_of_other_kinds_with_the_same_values_differ(self):
        resource, domain = ResourceRole("a", "b", "*"), DomainRole("a", "b", "*")

        assert resource != domain
        assert len({resource, domain}) == 2
        assert resource == ResourceRole("a", "b", "*")
