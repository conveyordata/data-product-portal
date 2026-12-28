from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.authorization.admin.elevations import AdminElevations
from app.authorization.admin.model import AdminElevation
from app.authorization.admin.recovery import recover_admin
from app.core.auth.auth import SYSTEM_ACCOUNT_BOT_EXTERNAL_ID
from app.events.enums import EventType
from app.events.model import Event
from tests.factories import AdminElevationFactory, UserFactory


class TestRecoverAdmin:
    def test_recover_admin__makes_the_user_admin_for_an_hour(self, session):
        _system_account()
        user = UserFactory()

        recover_admin(session, user.email)

        assert AdminElevations(session).is_admin(user.id)
        assert session.scalar(
            select(AdminElevation.expiry).where(AdminElevation.user_id == user.id)
        ) <= datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1)
        assert (
            session.scalar(select(Event.name).where(Event.subject_id == user.id))
            == EventType.ADMIN_ACCESS_RECOVERED
        )

    def test_recover_admin__ignores_email_case(self, session):
        _system_account()
        user = UserFactory(email="Jane.Doe@Example.com")

        recover_admin(session, "jane.doe@example.com")

        assert AdminElevations(session).is_admin(user.id)

    def test_recover_admin__prefers_the_exact_email(self, session):
        _system_account()
        UserFactory(email="jane.doe@example.com")
        exact = UserFactory(email="Jane.Doe@example.com")

        recover_admin(session, "Jane.Doe@example.com")

        assert AdminElevations(session).is_admin(exact.id)

    def test_recover_admin__refuses_an_ambiguous_email(self, session):
        _system_account()
        first = UserFactory(email="jane.doe@example.com")
        second = UserFactory(email="Jane.Doe@example.com")

        with pytest.raises(LookupError, match="Several users"):
            recover_admin(session, "JANE.DOE@example.com")

        assert not AdminElevations(session).is_admin(first.id)
        assert not AdminElevations(session).is_admin(second.id)

    def test_recover_admin__refuses_unknown_email(self, session):
        _system_account()

        with pytest.raises(LookupError):
            recover_admin(session, "nobody@example.com")

    def test_recover_admin__refuses_without_system_account(self, session):
        user = UserFactory()

        with pytest.raises(LookupError):
            recover_admin(session, user.email)

        assert not AdminElevations(session).is_admin(user.id)


def _system_account() -> None:
    user = UserFactory(external_id=SYSTEM_ACCOUNT_BOT_EXTERNAL_ID)
    AdminElevationFactory(user_id=user.id, expiry=None)
