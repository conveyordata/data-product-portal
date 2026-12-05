import pytest

from app.authorization.casbin.rules import ResourceRole, RuleScope


class TestRuleScope:
    def test_init__rejects_a_field_the_kind_lacks(self):
        with pytest.raises(ValueError, match="resorce"):
            RuleScope(ResourceRole, {"resorce": "x"})

    def test_matching_any__matches_a_rule_any_scope_holds(self):
        matches = RuleScope.matching_any(
            [
                RuleScope(ResourceRole, {"identity": "u1"}),
                RuleScope(ResourceRole, {"resource": "r2", "identity": "u2"}),
            ]
        )

        assert matches(["u1", "role", "anything"])
        assert matches(["u2", "role", "r2"])
        assert not matches(["u2", "role", "r1"])
        assert not matches(["u3", "role", "r2"])

    def test_matching_any__an_unscoped_kind_matches_every_rule(self):
        assert RuleScope.matching_any([RuleScope(ResourceRole)])(["a", "b", "c"])
