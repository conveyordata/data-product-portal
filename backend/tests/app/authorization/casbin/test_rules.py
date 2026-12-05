import pytest

from app.authorization.casbin.rules import ResourceRole, RuleScope


class TestRuleScope:
    def test_init__rejects_a_field_the_kind_lacks(self):
        with pytest.raises(ValueError, match="resorce"):
            RuleScope(ResourceRole, {"resorce": "x"})
