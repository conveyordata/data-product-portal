import pytest
from fastapi import HTTPException

from app.authorization.admin.elevations import AdminElevations
from app.authorization.admin.service import AdminService
from tests.admin_util import in_minutes
from tests.factories import UserFactory


class TestAdminService:
    def test_become_admin__refuses_a_user_who_may_not_become_admin(self, session):
        user = UserFactory()

        with pytest.raises(HTTPException) as error:
            AdminService(session).become_admin(user.id, in_minutes(10))

        assert error.value.status_code == 403
        assert AdminElevations(session).is_admin(user.id) is False
