import pytest

from app.authorization.casbin.rules import ResourceRole, RuleFilter


class TestRuleFilter:
    def test_rule_filter__refuses_a_field_its_kind_does_not_have(self):
        with pytest.raises(ValueError, match="ResourceRole has no field 'idenity'"):
            RuleFilter(ResourceRole, "idenity", "x")
