import pytest
from sqlalchemy import text  # noqa: TID251
from sqlalchemy.orm import Session

from app.authorization.casbin.rules import GlobalRole, ResourceRole, RuleScope
from app.authorization.casbin.table import CasbinRuleTable  # noqa: TID251
from tests.session_util import seed_rules

pytestmark = pytest.mark.seeds_casbin


class TestReplace:
    def test_replace__replaces_only_the_matching_rows(self, session: Session):
        seed_rules(ResourceRole("user", "old", "resource"), GlobalRole("user", "other"))

        CasbinRuleTable.replace(
            session,
            [RuleScope(ResourceRole, {"identity": "user", "resource": "resource"})],
            [ResourceRole("user", "new", "resource")],
        )

        rows = session.execute(
            text("SELECT ptype, v1 FROM casbin_rule WHERE v0 = 'user' ORDER BY v1")
        ).all()
        assert [tuple(row) for row in rows] == [("g", "new"), ("g3", "other")]
