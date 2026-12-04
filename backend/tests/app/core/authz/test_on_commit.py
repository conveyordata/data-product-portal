from app.core.authz.on_commit import on_commit
from tests.session_util import commit


class TestOnCommit:
    def test_on_commit__runs_the_change_after_the_commit(self, session):
        ran = []

        on_commit(session, lambda: ran.append("change"))
        assert ran == []
        commit(session)

        assert ran == ["change"]

    def test_on_commit__drops_the_change_on_rollback(self, session):
        ran = []

        on_commit(session, lambda: ran.append("change"))
        session.rollback()
        commit(session)

        assert ran == []

    def test_on_commit__runs_the_other_changes_when_one_fails(self, session):
        ran = []

        on_commit(session, lambda: 1 / 0)
        on_commit(session, lambda: ran.append("change"))
        commit(session)

        assert ran == ["change"]
