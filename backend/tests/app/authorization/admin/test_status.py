from uuid import uuid4

from sqlalchemy import insert

from app.authorization.admin.model import AdminElevation
from app.authorization.admin.status import AdminStatus
from tests.factories import AdminElevationFactory, UserFactory


class TestAdminStatus:
    def test_is_admin__forgets_its_answer_when_a_transaction_ends(self, session):
        user = UserFactory()
        status = AdminStatus(session)
        assert status.is_admin(user.id) is False

        with session.begin_nested():
            session.execute(insert(AdminElevation).values(id=uuid4(), user_id=user.id))

        assert status.is_admin(user.id) is True

    def test_current__prefers_a_permanent_elevation(self, session):
        user = UserFactory()
        AdminElevationFactory(user_id=user.id)
        AdminElevationFactory(user_id=user.id, expiry=None)

        assert AdminStatus(session).current(user.id).expiry is None
