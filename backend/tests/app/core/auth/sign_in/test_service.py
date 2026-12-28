import pytest
from sqlalchemy import false, func, select

from app.core.auth.oidc import OIDCIdentity
from app.core.auth.sign_in import IdentitySource, SignInService
from tests import engine
from tests.factories import UserFactory


def hide_rows_from_first_lookup(session, monkeypatch, *, subject_lookups):
    real_scalar, real_scalars = session.scalar, session.scalars
    hidden = {"scalar": subject_lookups, "scalars": True}

    def scalar(statement, *args, **kwargs):
        if hidden["scalar"]:
            hidden["scalar"] -= 1
            return None
        return real_scalar(statement, *args, **kwargs)

    def scalars(statement, *args, **kwargs):
        if hidden["scalars"]:
            hidden["scalars"] = False
            statement = statement.where(false())
        return real_scalars(statement, *args, **kwargs)

    monkeypatch.setattr(session, "scalar", scalar)
    monkeypatch.setattr(session, "scalars", scalars)


@pytest.mark.parametrize("email_verified", [True, False])
def test_sign_in__parallel_first_sign_in_returns_existing_user(
    session, monkeypatch, email_verified
):
    existing = UserFactory(external_id="race-sub", email="race@example.com")
    hide_rows_from_first_lookup(session, monkeypatch, subject_lookups=1)
    identity = OIDCIdentity(
        sub="race-sub", name="Race", given_name="Race", email="race@example.com"
    )

    user = SignInService(session).sign_in(
        "race-sub",
        identity,
        IdentitySource.USERINFO,
        {"email_verified": email_verified, "email": "race@example.com"},
    )

    assert user.id == existing.id


def test_sign_in__conflicting_create_retries_and_returns_existing_user(
    session, monkeypatch
):
    existing = UserFactory(external_id="race-sub", email="race@example.com")
    hide_rows_from_first_lookup(session, monkeypatch, subject_lookups=2)
    identity = OIDCIdentity(
        sub="race-sub", name="Race", given_name="Race", email="race@example.com"
    )

    user = SignInService(session).sign_in(
        "race-sub", identity, IdentitySource.NO_OIDC, {}
    )

    assert user.id == existing.id


def test_sign_in__parallel_email_claim_keeps_old_email(session, monkeypatch):
    known = UserFactory(external_id="known-sub", email="old@example.com")
    UserFactory(external_id="new-sub", email="new@example.com")
    hide_rows_from_first_lookup(session, monkeypatch, subject_lookups=0)
    identity = OIDCIdentity(
        sub="known-sub", name="Known", given_name="Known", email="new@example.com"
    )

    user = SignInService(session).sign_in(
        "known-sub", identity, IdentitySource.NO_OIDC, {}
    )

    assert user.id == known.id
    session.refresh(known)
    assert known.email == "old@example.com"


def test_sign_in__first_sign_in_locks_email_in_any_case(session):
    identity = OIDCIdentity(
        sub="new-sub", name="Karel", given_name="Karel", email="Karel@Example.com"
    )

    SignInService(session).sign_in("new-sub", identity, IdentitySource.NO_OIDC, {})

    with engine.connect() as other:
        assert not other.scalar(
            select(
                func.pg_try_advisory_xact_lock(
                    func.hashtext("user_email"), func.hashtext("karel@example.com")
                )
            )
        )
