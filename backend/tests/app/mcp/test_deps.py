from types import SimpleNamespace
from unittest.mock import patch

from app.mcp.deps import get_mcp_authenticated_user
from app.settings import settings
from tests.factories import UserFactory


def test_get_mcp_authenticated_user__x_user_picks_the_user(monkeypatch, session):
    monkeypatch.setattr(settings, "OIDC_ENABLED", False)
    user = UserFactory(external_id="alice@example.com")

    with patch(
        "app.mcp.deps.get_http_headers", return_value={"x-user": "alice@example.com"}
    ):
        found = get_mcp_authenticated_user(db=session)

    assert found.id == user.id


def test_get_mcp_authenticated_user__ignores_x_user_with_oidc(monkeypatch, session):
    monkeypatch.setattr(settings, "OIDC_ENABLED", True)
    user = UserFactory(external_id="subject-1")
    UserFactory(external_id="alice@example.com")
    token = SimpleNamespace(
        client_id="client",
        scopes=[],
        claims={"upstream_claims": {"sub": "subject-1"}},
    )

    with (
        patch("app.mcp.deps.get_access_token", return_value=token),
        patch(
            "app.mcp.deps.get_http_headers",
            return_value={"x-user": "alice@example.com"},
        ),
    ):
        found = get_mcp_authenticated_user(db=session)

    assert found.id == user.id
