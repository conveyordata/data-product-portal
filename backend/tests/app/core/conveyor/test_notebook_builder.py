import importlib
from unittest.mock import patch

import pytest
from fastapi import HTTPException, status

from app.core.conveyor import notebook_builder


@pytest.mark.parametrize("oidc_enabled", ["true", "false"])
def test_import__does_not_fetch_oidc_configuration(monkeypatch, oidc_enabled):
    monkeypatch.setenv("OIDC_ENABLED", oidc_enabled)
    monkeypatch.delenv("CONVEYOR_API_KEY", raising=False)
    monkeypatch.delenv("CONVEYOR_SECRET", raising=False)

    with patch("httpx.get", side_effect=AssertionError("OIDC request during import")):
        importlib.reload(notebook_builder)


@pytest.mark.parametrize("oidc_enabled", ["true", "false"])
def test_authenticate__uses_conveyor_credentials(monkeypatch, oidc_enabled):
    monkeypatch.setenv("OIDC_ENABLED", oidc_enabled)
    monkeypatch.setenv("CONVEYOR_API_KEY", "conveyor-client")
    monkeypatch.setenv("CONVEYOR_SECRET", "conveyor-secret")
    monkeypatch.setenv("OIDC_CLIENT_ID", "portal-client")
    monkeypatch.setenv("OIDC_CLIENT_SECRET", "portal-secret")

    with (
        patch("httpx.get", side_effect=AssertionError("Unexpected OIDC request")),
        patch("app.core.conveyor.notebook_builder.requests.Session") as session,
    ):
        session.return_value.post.return_value.json.return_value = {
            "access_token": "conveyor-token"
        }
        service = notebook_builder.NotebookBuilderConveyor()

        assert service.authenticate() == "conveyor-token"
        assert session.return_value.auth == ("conveyor-client", "conveyor-secret")
        session.return_value.post.assert_called_once_with(
            "https://auth.dataminded.cloud/oauth2/token",
            data={
                "grant_type": "client_credentials",
                "client_id": "conveyor-client",
                "client_secret": "conveyor-secret",
            },
        )


@pytest.mark.parametrize("missing", ["CONVEYOR_API_KEY", "CONVEYOR_SECRET"])
def test_authenticate__missing_credentials_are_rejected(monkeypatch, missing):
    monkeypatch.setenv("OIDC_ENABLED", "false")
    monkeypatch.setenv("CONVEYOR_API_KEY", "conveyor-client")
    monkeypatch.setenv("CONVEYOR_SECRET", "conveyor-secret")
    monkeypatch.delenv(missing)
    service = notebook_builder.NotebookBuilderConveyor()

    with patch("app.core.conveyor.notebook_builder.requests.Session") as session:
        with pytest.raises(HTTPException) as error:
            service.authenticate()

        assert error.value.status_code == status.HTTP_501_NOT_IMPLEMENTED
        session.assert_not_called()
