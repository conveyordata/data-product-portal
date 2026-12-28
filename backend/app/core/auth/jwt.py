from typing import Any

import jwt
from jwt.exceptions import (
    ExpiredSignatureError,
    InvalidAudienceError,
    PyJWKClientConnectionError,
    PyJWTError,
)
from pydantic import BaseModel, Field

from app.core.auth.oidc import OIDCConfiguration
from app.core.logging import logger

oidc = OIDCConfiguration()


def get_oidc():
    return oidc


class JWTToken(BaseModel):
    sub: str
    token: str
    claims: dict[str, Any] = Field(default_factory=dict)


class JWTTokenValid:
    def __init__(self, token: str):
        self.oidc = get_oidc()
        self.logger = logger
        self.token = token
        self.valid_jwt_token: dict[str, str] = {}

    def is_valid(self) -> bool:
        verifiable_token = self.token[len("Bearer ") :]
        try:
            self.valid_jwt_token = jwt.decode(
                jwt=verifiable_token,
                key=self.oidc.jwks_client.get_signing_key_from_jwt(verifiable_token),
                algorithms=["RS256"],
                issuer=self.oidc.authority,
                audience=self.oidc.audience,
            )
            # Tokens without aud (Cognito access tokens) only pass for our own client
            if (
                self.oidc.audience is None
                and self.valid_jwt_token.get("client_id") != self.oidc.client_id
            ):
                raise InvalidAudienceError("Token was issued to another client")
        except PyJWKClientConnectionError as e:
            self.logger.warning(f"Access token rejected, signing keys unavailable: {e}")
            return False
        except ExpiredSignatureError:
            self.logger.debug("Access token rejected: expired")
            return False
        except PyJWTError as e:
            self.logger.debug(f"Access token rejected: {e}")
            return False
        except Exception as e:
            self.logger.warning(f"Access token rejected, unexpected error: {e!r}")
            return False
        return True
