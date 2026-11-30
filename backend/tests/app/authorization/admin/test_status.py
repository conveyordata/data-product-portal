from uuid import uuid4

from sqlalchemy import insert

from app.authorization.admin.model import AdminElevation
from app.authorization.admin.status import AdminStatus
from tests.factories import UserFactory


class TestAdminStatus:
    def test_is_admin__forgets_its_answer_when_a_transaction_ends(self, session):
        user = UserFactory()
        status = AdminStatus(session)
        assert status.is_admin(user.id) is False

        with session.begin_nested():
            session.execute(insert(AdminElevation).values(id=uuid4(), user_id=user.id))

        assert status.is_admin(user.id) is True
