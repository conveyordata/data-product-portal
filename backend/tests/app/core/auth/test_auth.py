import importlib
import json
import time
from datetime import datetime, timezone
from unittest.mock import patch

import httpx
import jwt as pyjwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException, status
from jwt.algorithms import RSAAlgorithm
from sqlalchemy import func, select

from app.core.auth import jwt as jwt_module
from app.core.auth.auth import SYSTEM_ACCOUNT_BOT_EXTERNAL_ID
from app.settings import settings
from app.users.model import User
from tests.factories import UserFactory


@pytest.fixture
def force_oidc_enabled():
    """Force OIDC_ENABLED to be True for testing"""
    settings.OIDC_ENABLED = True

    # Reload the auth module to pick up the new setting
    import app.core.auth.auth

    importlib.reload(app.core.auth.auth)
    yield
    settings.OIDC_ENABLED = False
    # Reload the auth module to pick up the new setting
    import app.core.auth.auth

    importlib.reload(app.core.auth.auth)


class TestCoreAuthentication:
    def test_api_key_authenticated_no_api_key_no_jwt_raises_403(
        self, force_oidc_enabled
    ):
        """Test that when both api_key and jwt_token are None, it raises 403"""
        from app.core.auth.auth import api_key_authenticated

        with pytest.raises(HTTPException) as exc_info:
            api_key_authenticated(api_key=None, jwt_token=None)

        assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN
        assert exc_info.value.detail == "Unauthenticated"

    @patch("app.core.auth.auth.secured_call")
    def test_api_key_authenticated_no_api_key_with_jwt_calls_secured_call(
        self, mock_secured_call, force_oidc_enabled
    ):
        """Test that when api_key is None but jwt_token exists, it calls secured_call"""
        from app.core.auth.auth import JWTToken, api_key_authenticated

        mock_jwt_token = "test_jwt_token"
        mock_secured_call.return_value = JWTToken(sub="test_user", token=mock_jwt_token)

        result = api_key_authenticated(api_key=None, jwt_token=mock_jwt_token)

        mock_secured_call.assert_called_once_with(mock_jwt_token)
        assert result.sub == "test_user"
        assert result.token == mock_jwt_token

    def test_api_key_authenticated_with_api_key_returns_system_account(
        self, force_oidc_enabled
    ):
        """Test that when api_key is provided, it returns system account token"""
        from app.core.auth.auth import api_key_authenticated

        mock_api_key = "valid_api_key"

        result = api_key_authenticated(api_key=mock_api_key, jwt_token=None)

        assert result.sub == SYSTEM_ACCOUNT_BOT_EXTERNAL_ID
        assert result.token == ""

    def test_api_key_authenticated_with_both_api_key_and_jwt_prefers_api_key(
        self, force_oidc_enabled
    ):
        """Test that when both api_key and jwt_token are provided, it uses api_key"""
        from app.core.auth.auth import api_key_authenticated

        mock_api_key = "valid_api_key"
        mock_jwt_token = "test_jwt_token"

        result = api_key_authenticated(api_key=mock_api_key, jwt_token=mock_jwt_token)

        assert result.sub == SYSTEM_ACCOUNT_BOT_EXTERNAL_ID
        assert result.token == ""

    def test_api_key_authenticated_empty_string_api_key_with_jwt(
        self, force_oidc_enabled
    ):
        """Test that empty string api_key is treated as falsy and uses JWT"""
        from app.core.auth.auth import JWTToken, api_key_authenticated

        with patch("app.core.auth.auth.secured_call") as mock_secured_call:
            mock_jwt_token = "test_jwt_token"
            mock_secured_call.return_value = JWTToken(
                sub="test_user", token=mock_jwt_token
            )

            result = api_key_authenticated(api_key="", jwt_token=mock_jwt_token)

            mock_secured_call.assert_called_once_with(mock_jwt_token)
            assert result.sub == "test_user"


ISSUER = "https://idp.example.com"
USERINFO_URL = "https://idp.example.com/userinfo"
KID = "test-kid"
SIGNING_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def idp(monkeypatch, force_oidc_enabled):
    def configure(
        audience, source="userinfo", user_id_claim="sub", email_claim="email"
    ):
        monkeypatch.setattr(settings, "OIDC_IDENTITY_SOURCE", source)
        monkeypatch.setattr(settings, "OIDC_USER_ID_CLAIM", user_id_claim)
        monkeypatch.setattr(settings, "OIDC_EMAIL_CLAIM", email_claim)
        monkeypatch.setattr(
            jwt_module.oidc,
            "jwks_client",
            jwks_client({KID: SIGNING_KEY}),
            raising=False,
        )
        monkeypatch.setattr(
            jwt_module.oidc, "client_id", COGNITO_CLIENT_ID, raising=False
        )
        monkeypatch.setattr(jwt_module.oidc, "authority", ISSUER, raising=False)
        monkeypatch.setattr(jwt_module.oidc, "audience", audience, raising=False)
        monkeypatch.setattr(
            jwt_module.oidc, "userinfo_endpoint", USERINFO_URL, raising=False
        )

    return configure


def jwks_client(keys_by_kid):
    jwks = {
        "keys": [
            {**json.loads(RSAAlgorithm.to_jwk(key.public_key())), "kid": kid}
            for kid, key in keys_by_kid.items()
        ]
    }
    client = pyjwt.PyJWKClient("https://idp.example.com/jwks")
    client.fetch_data = lambda: jwks
    return client


@pytest.fixture
def entra_idp(idp):
    idp(
        audience=ENTRA_AUDIENCE,
        source="access_token",
        user_id_claim="oid",
        email_claim="preferred_username",
    )


def sign(claims, key=SIGNING_KEY, expires_in=300, kid=KID):
    now = int(time.time())
    payload = {"iss": ISSUER, "iat": now, "exp": now + expires_in, **claims}
    return "Bearer " + pyjwt.encode(
        payload, key, algorithm="RS256", headers={"kid": kid}
    )


def userinfo_returns(status_code, body=None):
    request = httpx.Request("POST", USERINFO_URL)
    if isinstance(body, str):
        response = httpx.Response(status_code, text=body, request=request)
    else:
        response = httpx.Response(status_code, json=body, request=request)
    return patch("app.core.auth.auth.httpx.post", return_value=response)


def log_in(bearer, session):
    from app.core.auth.auth import api_key_authenticated, get_authenticated_user

    token = api_key_authenticated(api_key=None, jwt_token=bearer)
    return get_authenticated_user(token=token, db=session)


def stored_user(session, external_id):
    return session.scalar(select(User).where(User.external_id == external_id))


COGNITO_CLIENT_ID = "cognito-client"
COGNITO_ACCESS_TOKEN = {
    "sub": "cognito-sub-1",
    "cognito:groups": ["admins"],
    "client_id": COGNITO_CLIENT_ID,
    "origin_jti": "origin",
    "event_id": "event",
    "token_use": "access",
    "scope": "openid profile email",
    "auth_time": 1,
    "jti": "jti",
    "username": "bob",
}
KEYCLOAK_ACCESS_TOKEN = {
    "sub": "keycloak-sub-1",
    "aud": "portal",
    "azp": "portal",
    "typ": "Bearer",
    "scope": "openid profile email",
    "email_verified": True,
    "name": "Karel Token",
    "preferred_username": "karel",
    "given_name": "Karel",
    "family_name": "Token",
    "email": "karel@example.com",
}
ENTRA_AUDIENCE = "00001111-aaaa-2222-bbbb-3333cccc4444"
ENTRA_ACCESS_TOKEN = {
    "sub": "entra-pairwise-sub-1",
    "aud": ENTRA_AUDIENCE,
    "azp": "5555eeee-6666-ffff-7777-8888aaaa9999",
    "oid": "object-id-1",
    "tid": "tenant-id-1",
    "ver": "2.0",
    "scp": "access_as_user",
    "name": "Anna van Dijk",
    "preferred_username": "anna@contoso.com",
}


class TestUserinfoIdentitySource:
    def test_get_authenticated_user__cognito_reads_identity_from_userinfo(
        self, idp, session
    ):
        idp(audience=None)
        bearer = sign(COGNITO_ACCESS_TOKEN)
        body = {
            "sub": "cognito-sub-1",
            "email_verified": "true",
            "email": "bob@example.com",
            "name": "Bob Builder",
            "given_name": "Bob",
            "family_name": "Builder",
            "username": "bob",
        }

        with userinfo_returns(200, body) as post:
            log_in(bearer, session)

        post.assert_called_once_with(
            url=USERINFO_URL, headers={"Authorization": bearer}
        )
        user = stored_user(session, "cognito-sub-1")
        assert (user.email, user.first_name, user.last_name) == (
            "bob@example.com",
            "Bob",
            "Builder",
        )

    def test_get_authenticated_user__keycloak_uses_userinfo_over_token_claims(
        self, idp, session
    ):
        idp(audience="portal")
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)
        body = {
            "sub": "keycloak-sub-1",
            "name": "Karel Userinfo",
            "given_name": "Karel",
            "family_name": "Userinfo",
            "email": "karel.userinfo@example.com",
            "email_verified": True,
            "preferred_username": "karel",
        }

        with userinfo_returns(200, body):
            log_in(bearer, session)

        user = stored_user(session, "keycloak-sub-1")
        assert (user.email, user.last_name) == (
            "karel.userinfo@example.com",
            "Userinfo",
        )

    @pytest.mark.parametrize(
        "outage",
        [
            pytest.param(
                {
                    "return_value": httpx.Response(
                        503, json={}, request=httpx.Request("POST", USERINFO_URL)
                    )
                },
                id="server-error",
            ),
            pytest.param(
                {"side_effect": httpx.ConnectTimeout("timed out")}, id="timeout"
            ),
            pytest.param(
                {
                    "return_value": httpx.Response(
                        200,
                        text="<html>maintenance</html>",
                        request=httpx.Request("POST", USERINFO_URL),
                    )
                },
                id="html-page",
            ),
            pytest.param(
                {
                    "return_value": httpx.Response(
                        429, request=httpx.Request("POST", USERINFO_URL)
                    )
                },
                id="rate-limited",
            ),
            pytest.param(
                {
                    "return_value": httpx.Response(
                        302,
                        headers={"location": "/login"},
                        request=httpx.Request("POST", USERINFO_URL),
                    )
                },
                id="redirect",
            ),
        ],
    )
    def test_get_authenticated_user__userinfo_outage_returns_503_and_keeps_user(
        self, idp, session, outage
    ):
        idp(audience="portal")
        user = UserFactory(external_id="other-sub", email="karel.userinfo@example.com")
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)

        with (
            patch("app.core.auth.auth.httpx.post", **outage),
            pytest.raises(HTTPException) as exc_info,
        ):
            log_in(bearer, session)

        assert exc_info.value.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
        assert stored_user(session, "keycloak-sub-1") is None
        session.refresh(user)
        assert user.external_id == "other-sub"

    @pytest.mark.parametrize(
        ("status_code", "body"),
        [
            pytest.param(400, {"error": "invalid_request"}, id="bad-request"),
            pytest.param(401, {"error": "invalid_token"}, id="rejected"),
            pytest.param(403, {"error": "insufficient_scope"}, id="forbidden"),
            pytest.param(200, "null", id="json-null"),
            pytest.param(
                200,
                {"sub": "keycloak-sub-1", "name": "Karel", "email": "admin@localhost"},
                id="email-the-portal-rejects",
            ),
            pytest.param(200, {"sub": "keycloak-sub-1", "email": ""}, id="empty-email"),
            pytest.param(200, [], id="json-list"),
            pytest.param(
                200, {"sub": "keycloak-sub-1", "name": "Karel"}, id="no-email"
            ),
            pytest.param(
                200,
                {"sub": "keycloak-sub-1", "name": "Karel", "email": "karel@"},
                id="invalid-email",
            ),
        ],
    )
    def test_get_authenticated_user__unusable_userinfo_is_rejected_without_fallback(
        self, idp, session, status_code, body
    ):
        idp(audience="portal")
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)

        with (
            userinfo_returns(status_code, body),
            pytest.raises(HTTPException) as exc_info,
        ):
            log_in(bearer, session)

        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
        assert stored_user(session, "keycloak-sub-1") is None

    def test_get_authenticated_user__known_user_skips_userinfo(self, idp, session):
        idp(audience="portal")
        UserFactory(external_id="keycloak-sub-1", email="karel@example.com")
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)

        with userinfo_returns(200, {}) as post:
            user = log_in(bearer, session)

        post.assert_not_called()
        assert user.email == "karel@example.com"

    def test_get_authenticated_user__userinfo_email_links_new_subject(
        self, idp, session
    ):
        idp(audience="portal")
        existing = UserFactory(external_id="old-sub", email="karel@example.com")
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)
        body = {**KEYCLOAK_ACCESS_TOKEN, "email": "karel@example.com"}

        with userinfo_returns(200, body):
            log_in(bearer, session)

        session.refresh(existing)
        assert existing.external_id == "keycloak-sub-1"

    @pytest.mark.parametrize(
        "claims",
        [
            pytest.param({}, id="missing"),
            pytest.param({"email_verified": False}, id="false"),
            pytest.param({"email_verified": "false"}, id="false-string"),
        ],
    )
    def test_get_authenticated_user__unverified_userinfo_email_cannot_take_over_account(
        self, idp, session, claims
    ):
        idp(audience="portal")
        existing = UserFactory(external_id="admin-sub", email="karel@example.com")
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)
        unverified = {
            k: v for k, v in KEYCLOAK_ACCESS_TOKEN.items() if k != "email_verified"
        }
        body = {**unverified, **claims}

        with userinfo_returns(200, body), pytest.raises(HTTPException) as exc_info:
            log_in(bearer, session)

        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
        session.refresh(existing)
        assert existing.external_id == "admin-sub"
        assert stored_user(session, "keycloak-sub-1") is None

    def test_authorize_user__email_change_to_taken_address_keeps_old_email(
        self, idp, session
    ):
        idp(audience="portal")
        known = UserFactory(external_id="keycloak-sub-1", email="karel@example.com")
        other = UserFactory(external_id="other-sub", email="taken@example.com")
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)
        body = {**KEYCLOAK_ACCESS_TOKEN, "email": "taken@example.com"}
        from app.core.auth.auth import authorize_user, secured_call

        with userinfo_returns(200, body):
            user = authorize_user(token=secured_call(token=bearer), db=session)

        assert user.id == known.id
        session.refresh(known)
        session.refresh(other)
        assert (known.email, other.email) == ("karel@example.com", "taken@example.com")
        assert (known.first_name, known.last_name) == ("Karel", "Token")

    def test_authorize_user__unverified_email_change_keeps_old_email(
        self, idp, session
    ):
        idp(audience="portal")
        known = UserFactory(external_id="keycloak-sub-1", email="karel@example.com")
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)
        body = {
            **KEYCLOAK_ACCESS_TOKEN,
            "email": "victim@example.com",
            "email_verified": False,
        }
        from app.core.auth.auth import authorize_user, secured_call

        with userinfo_returns(200, body):
            authorize_user(token=secured_call(token=bearer), db=session)

        session.refresh(known)
        assert known.email == "karel@example.com"

    @pytest.mark.parametrize(
        ("email_verified", "trusted"),
        [
            pytest.param(True, False, id="verified"),
            pytest.param(False, True, id="trusted-unverified"),
        ],
    )
    def test_authorize_user__email_change_updates_email(
        self, idp, session, monkeypatch, email_verified, trusted
    ):
        idp(audience="portal")
        monkeypatch.setattr(settings, "OIDC_TRUST_UNVERIFIED_EMAIL", trusted)
        known = UserFactory(external_id="keycloak-sub-1", email="old@example.com")
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)
        body = {**KEYCLOAK_ACCESS_TOKEN, "email_verified": email_verified}
        from app.core.auth.auth import authorize_user, secured_call

        with userinfo_returns(200, body):
            authorize_user(token=secured_call(token=bearer), db=session)

        session.refresh(known)
        assert known.email == "karel@example.com"

    def test_get_authenticated_user__email_links_regardless_of_case(self, idp, session):
        idp(audience="portal")
        existing = UserFactory(external_id="old-sub", email="Karel@Example.com")
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)

        with userinfo_returns(200, KEYCLOAK_ACCESS_TOKEN):
            log_in(bearer, session)

        session.refresh(existing)
        assert existing.external_id == "keycloak-sub-1"
        assert (
            session.scalar(
                select(func.count())
                .select_from(User)
                .where(func.lower(User.email) == "karel@example.com")
            )
            == 1
        )

    def test_get_authenticated_user__email_links_where_postgres_lowers_differently(
        self, idp, session
    ):
        idp(audience="portal")
        existing = UserFactory(external_id="old-sub", email="ΣΟΦΙΑΣ@example.com")
        body = {**KEYCLOAK_ACCESS_TOKEN, "email": "ΣΟΦΙΑΣ@example.com"}

        with userinfo_returns(200, body):
            log_in(sign(KEYCLOAK_ACCESS_TOKEN), session)

        session.refresh(existing)
        assert existing.external_id == "keycloak-sub-1"

    def test_get_authenticated_user__email_of_several_users_is_refused(
        self, idp, session
    ):
        idp(audience="portal")
        upper = UserFactory(external_id="upper-sub", email="Karel@Example.com")
        lower = UserFactory(external_id="lower-sub", email="karel@example.com")
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)

        with (
            userinfo_returns(200, KEYCLOAK_ACCESS_TOKEN),
            pytest.raises(HTTPException) as exc_info,
        ):
            log_in(bearer, session)

        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
        session.refresh(upper)
        session.refresh(lower)
        assert (upper.external_id, lower.external_id) == ("upper-sub", "lower-sub")

    def test_authorize_user__case_only_email_change_keeps_stored_email(
        self, idp, session
    ):
        idp(audience="portal")
        known = UserFactory(external_id="keycloak-sub-1", email="karel@example.com")
        UserFactory(external_id="other-sub", email="Karel@Example.com")
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)
        body = {**KEYCLOAK_ACCESS_TOKEN, "email": "Karel@Example.com"}
        from app.core.auth.auth import authorize_user, secured_call

        with userinfo_returns(200, body):
            authorize_user(token=secured_call(token=bearer), db=session)

        session.refresh(known)
        assert known.email == "karel@example.com"

    def test_get_authenticated_user__unverified_first_sign_in_is_refused(
        self, idp, session
    ):
        idp(audience="portal")
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)
        body = {**KEYCLOAK_ACCESS_TOKEN, "email_verified": False}

        with userinfo_returns(200, body), pytest.raises(HTTPException) as exc_info:
            log_in(bearer, session)

        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
        assert stored_user(session, "keycloak-sub-1") is None

    def test_get_authenticated_user__verified_punycode_email_creates_user(
        self, idp, session
    ):
        idp(audience="portal")
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)
        body = {**KEYCLOAK_ACCESS_TOKEN, "email": "karel@xn--bcher-kva.de"}

        with userinfo_returns(200, body):
            log_in(bearer, session)

        assert stored_user(session, "keycloak-sub-1").email == "karel@bücher.de"

    def test_get_authenticated_user__trusted_unverified_email_creates_user(
        self, idp, session, monkeypatch
    ):
        idp(audience="portal")
        monkeypatch.setattr(settings, "OIDC_TRUST_UNVERIFIED_EMAIL", True)
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)
        body = {**KEYCLOAK_ACCESS_TOKEN, "email_verified": False}

        with userinfo_returns(200, body):
            log_in(bearer, session)

        assert stored_user(session, "keycloak-sub-1").email == "karel@example.com"

    def test_get_authenticated_user__trusted_unverified_email_links_existing_user(
        self, idp, session, monkeypatch
    ):
        idp(audience="portal")
        monkeypatch.setattr(settings, "OIDC_TRUST_UNVERIFIED_EMAIL", True)
        existing = UserFactory(external_id="old-sub", email="karel@example.com")
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)
        body = {**KEYCLOAK_ACCESS_TOKEN, "email_verified": False}

        with userinfo_returns(200, body):
            log_in(bearer, session)

        session.refresh(existing)
        assert existing.external_id == "keycloak-sub-1"


@pytest.mark.usefixtures("entra_idp")
class TestAccessTokenIdentitySource:
    def test_get_authenticated_user__entra_reads_identity_from_token_claims(
        self, session
    ):
        bearer = sign(ENTRA_ACCESS_TOKEN)

        with userinfo_returns(200, {}) as post:
            log_in(bearer, session)

        post.assert_not_called()
        user = stored_user(session, "object-id-1")
        assert (user.email, user.first_name, user.last_name) == (
            "anna@contoso.com",
            "Anna van",
            "Dijk",
        )

    def test_authorize_user__entra_email_change_updates_email(self, session):
        known = UserFactory(external_id="object-id-1", email="old@contoso.com")
        bearer = sign(ENTRA_ACCESS_TOKEN)
        from app.core.auth.auth import authorize_user, secured_call

        authorize_user(token=secured_call(token=bearer), db=session)

        session.refresh(known)
        assert known.email == "anna@contoso.com"

    def test_get_authenticated_user__trusted_entra_email_links_existing_user(
        self, session, monkeypatch
    ):
        monkeypatch.setattr(settings, "OIDC_TRUST_UNVERIFIED_EMAIL", True)
        existing = UserFactory(external_id="old-sub", email="anna@contoso.com")
        bearer = sign(ENTRA_ACCESS_TOKEN)

        log_in(bearer, session)

        session.refresh(existing)
        assert existing.external_id == "object-id-1"

    def test_get_authenticated_user__entra_uses_optional_email_and_name_claims(
        self, session, monkeypatch
    ):
        monkeypatch.setattr(settings, "OIDC_EMAIL_CLAIM", "email")
        bearer = sign(
            {
                **ENTRA_ACCESS_TOKEN,
                "given_name": "Anna",
                "family_name": "van Dijk",
                "email": "anna.vandijk@contoso.com",
            }
        )

        with userinfo_returns(200, {}):
            log_in(bearer, session)

        user = stored_user(session, "object-id-1")
        assert (user.email, user.first_name, user.last_name) == (
            "anna.vandijk@contoso.com",
            "Anna",
            "van Dijk",
        )

    @pytest.mark.parametrize(
        "claims",
        [
            pytest.param({}, id="email-claim-missing"),
            pytest.param({"email": "+3212345678"}, id="email-claim-not-an-address"),
        ],
    )
    def test_get_authenticated_user__token_without_configured_email_is_rejected(
        self, session, monkeypatch, claims
    ):
        monkeypatch.setattr(settings, "OIDC_EMAIL_CLAIM", "email")
        bearer = sign({**ENTRA_ACCESS_TOKEN, **claims})

        with pytest.raises(HTTPException) as exc_info:
            log_in(bearer, session)

        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
        assert stored_user(session, "object-id-1") is None

    def test_get_authenticated_user__email_domain_case_matches_existing_user(
        self, session
    ):
        existing = UserFactory(external_id="old-sub", email="anna@contoso.com")
        bearer = sign(
            {
                **ENTRA_ACCESS_TOKEN,
                "preferred_username": "anna@CONTOSO.COM",
                "email": "anna@CONTOSO.COM",
                "email_verified": True,
            }
        )

        log_in(bearer, session)

        session.refresh(existing)
        assert existing.external_id == "object-id-1"

    def test_get_authenticated_user__configured_user_id_claim_replaces_sub(
        self, session
    ):
        claims = {k: v for k, v in ENTRA_ACCESS_TOKEN.items() if k != "sub"}

        log_in(sign(claims), session)

        assert stored_user(session, "object-id-1").email == "anna@contoso.com"

    @pytest.mark.parametrize("value", [12345, ["object-id-1"], {"id": "1"}])
    def test_secured_call__non_string_user_id_claim_is_rejected(self, session, value):

        with pytest.raises(HTTPException) as exc_info:
            log_in(sign({**ENTRA_ACCESS_TOKEN, "oid": value}), session)

        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED

    def test_secured_call__token_without_user_id_claim_is_rejected(self, session):
        claims = {k: v for k, v in ENTRA_ACCESS_TOKEN.items() if k != "oid"}

        with pytest.raises(HTTPException) as exc_info:
            log_in(sign(claims), session)

        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
        assert stored_user(session, "entra-pairwise-sub-1") is None

    @pytest.mark.parametrize(
        ("verified", "email"),
        [
            pytest.param(True, "anna@contoso.com", id="boolean"),
            pytest.param("true", "anna@contoso.com", id="string"),
            pytest.param(True, "anna@CONTOSO.COM", id="domain-case"),
        ],
    )
    def test_get_authenticated_user__verified_email_links_existing_user(
        self, session, verified, email
    ):
        existing = UserFactory(external_id="old-sub", email="anna@contoso.com")
        bearer = sign(
            {
                **ENTRA_ACCESS_TOKEN,
                "email": email,
                "email_verified": verified,
            }
        )

        log_in(bearer, session)

        session.refresh(existing)
        assert existing.external_id == "object-id-1"

    @pytest.mark.parametrize(
        "claims",
        [
            pytest.param({}, id="missing"),
            pytest.param({"email_verified": False}, id="false"),
            pytest.param({"email_verified": "false"}, id="false-string"),
            pytest.param({"email_verified": 1}, id="not-a-boolean"),
            pytest.param(
                {"email_verified": True, "email": "attacker@example.com"},
                id="verified-flag-for-another-address",
            ),
        ],
    )
    def test_get_authenticated_user__unverified_email_cannot_take_over_account(
        self, session, claims
    ):
        existing = UserFactory(external_id="admin-sub", email="anna@contoso.com")
        bearer = sign({**ENTRA_ACCESS_TOKEN, **claims})

        with pytest.raises(HTTPException) as exc_info:
            log_in(bearer, session)

        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
        assert "access token doesn't mark" in exc_info.value.detail
        session.refresh(existing)
        assert existing.external_id == "admin-sub"
        assert stored_user(session, "object-id-1") is None


class TestAccessTokenValidation:
    @pytest.mark.parametrize("source", ["userinfo", "access_token"])
    @pytest.mark.parametrize(
        "bearer",
        [
            pytest.param(sign(ENTRA_ACCESS_TOKEN, expires_in=-60), id="expired"),
            pytest.param(sign({**ENTRA_ACCESS_TOKEN, "aud": "other"}), id="audience"),
            pytest.param(sign(ENTRA_ACCESS_TOKEN, key=OTHER_KEY), id="signature"),
            pytest.param("Bearer not-a-jwt", id="malformed"),
        ],
    )
    def test_secured_call__invalid_token_is_rejected_before_identity_lookup(
        self, idp, session, bearer, source
    ):
        idp(audience=ENTRA_AUDIENCE, source=source)

        with (
            userinfo_returns(200, {}) as post,
            pytest.raises(HTTPException) as exc_info,
        ):
            log_in(bearer, session)

        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
        post.assert_not_called()
        assert stored_user(session, "entra-pairwise-sub-1") is None

    def test_secured_call__token_without_audience_for_other_client_is_rejected(
        self, idp, session
    ):
        idp(audience=None)
        bearer = sign({**COGNITO_ACCESS_TOKEN, "client_id": "other-client"})

        with (
            userinfo_returns(200, {}) as post,
            pytest.raises(HTTPException) as exc_info,
        ):
            log_in(bearer, session)

        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
        post.assert_not_called()

    def test_secured_call__rotated_signing_key_is_fetched(
        self, entra_idp, monkeypatch, session
    ):
        client = jwks_client({KID: SIGNING_KEY})
        client.get_signing_key(KID)
        client.fetch_data = jwks_client({"rotated": OTHER_KEY}).fetch_data
        monkeypatch.setattr(jwt_module.oidc, "jwks_client", client)

        log_in(sign(ENTRA_ACCESS_TOKEN, key=OTHER_KEY, kid="rotated"), session)

        assert stored_user(session, "object-id-1") is not None

    def test_secured_call__unreachable_signing_keys_are_rejected_with_warning(
        self, entra_idp, monkeypatch, session
    ):
        client = pyjwt.PyJWKClient("https://idp.example.com/jwks")

        def unreachable():
            raise pyjwt.PyJWKClientConnectionError("down")

        client.fetch_data = unreachable
        monkeypatch.setattr(jwt_module.oidc, "jwks_client", client)

        with (
            patch("app.core.auth.jwt.logger") as logger,
            pytest.raises(HTTPException) as exc_info,
        ):
            log_in(sign(ENTRA_ACCESS_TOKEN), session)

        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
        logger.warning.assert_called_once()

    def test_authorize_user__missing_access_token_is_rejected(self, idp, session):
        idp(audience=ENTRA_AUDIENCE)
        from app.core.auth.auth import authorize_user, secured_call

        with pytest.raises(HTTPException) as exc_info:
            authorize_user(token=secured_call(token=None), db=session)

        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED


class TestDeactivatedUser:
    def test_get_authenticated_user__deactivated_user_is_refused(self, idp, session):
        idp(audience="portal")
        UserFactory(
            external_id="keycloak-sub-1",
            email="karel@example.com",
            deactivated_at=datetime.now(tz=timezone.utc),
        )
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)

        with pytest.raises(HTTPException) as exc_info:
            log_in(bearer, session)

        assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN

    def test_authorize_user__deactivated_user_is_refused_and_left_unchanged(
        self, idp, session
    ):
        idp(audience="portal")
        known = UserFactory(
            external_id="keycloak-sub-1",
            email="karel@example.com",
            first_name="Old",
            deactivated_at=datetime.now(tz=timezone.utc),
        )
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)
        from app.core.auth.auth import authorize_user, secured_call

        with (
            userinfo_returns(200, KEYCLOAK_ACCESS_TOKEN),
            pytest.raises(HTTPException) as exc_info,
        ):
            authorize_user(token=secured_call(token=bearer), db=session)

        assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN
        session.refresh(known)
        assert known.first_name == "Old"

    def test_get_authenticated_user__new_subject_with_deactivated_email_is_refused(
        self, idp, session
    ):
        idp(audience="portal")
        existing = UserFactory(
            external_id="old-sub",
            email="karel@example.com",
            deactivated_at=datetime.now(tz=timezone.utc),
        )
        bearer = sign(KEYCLOAK_ACCESS_TOKEN)

        with (
            userinfo_returns(200, KEYCLOAK_ACCESS_TOKEN),
            pytest.raises(HTTPException) as exc_info,
        ):
            log_in(bearer, session)

        assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN
        session.refresh(existing)
        assert existing.external_id == "old-sub"
        assert stored_user(session, "keycloak-sub-1") is None

    def test_get_authenticated_user__deactivated_default_user_is_refused(
        self, client, admin, session
    ):
        admin.deactivated_at = datetime.now(tz=timezone.utc)
        session.flush()

        assert client.get("/api/v2/users/current").status_code == 403
        assert client.get("/api/v2/users/current/groups").status_code == 403
