from typing import Annotated, Optional

import httpx
from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth.api_key import secured_api_key
from app.core.auth.jwt import JWTToken, JWTTokenValid
from app.core.auth.oidc import OIDCIdentity
from app.core.auth.sign_in import (
    IdentitySource,
    SignInRefusedError,
    SignInService,
    UserDeactivatedError,
)
from app.core.logging import logger
from app.database.database import SystemDbSession
from app.identities.model import Identity
from app.machine_users.model import find_machine_user_by_token_hash
from app.machine_users.token import hash_token
from app.settings import settings
from app.users.model import User as UserModel

SYSTEM_ACCOUNT_BOT_EXTERNAL_ID = "systemaccount_bot"

MachineKey = Annotated[
    Optional[str], Header(alias="x-machine-key", include_in_schema=False)
]


USER_DEACTIVATED_ERROR = HTTPException(
    status_code=status.HTTP_403_FORBIDDEN,
    detail="User is deactivated, contact a Portal admin",
)


def ensure_active(user: UserModel) -> UserModel:
    if user.deactivated_at is not None:
        raise USER_DEACTIVATED_ERROR
    return user


if settings.OIDC_ENABLED:
    from app.core.auth.jwt import oidc

    def unvalidated_token(
        token: Annotated[str, Depends(oidc.oidc_dependency)] = "",
    ) -> str:
        return token

    def secured_call(
        token: Annotated[str, Depends(oidc.oidc_dependency)],
    ) -> JWTToken:
        if not token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing access token",
            )
        jwt = JWTTokenValid(token)
        if not jwt.is_valid():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired access token",
            )
        sub = jwt.valid_jwt_token.get(settings.OIDC_USER_ID_CLAIM)
        if not sub or not isinstance(sub, str):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Access token lacks the user id claim",
            )
        return JWTToken(sub=sub, token=token, claims=jwt.valid_jwt_token)

    def authorize_user(
        token: Annotated[JWTToken, Depends(secured_call)],
        db: SystemDbSession,
    ) -> UserModel:
        source = IdentitySource(settings.OIDC_IDENTITY_SOURCE)
        if source == IdentitySource.ACCESS_TOKEN:
            identity, claims = _identity_from_claims(token), token.claims
        else:
            identity, claims = _identity_from_userinfo(token)
        return _sign_in(token, identity, source, claims, db)

    def _identity_from_userinfo(token: JWTToken) -> tuple[OIDCIdentity, dict]:
        try:
            response = httpx.post(
                url=oidc.userinfo_endpoint, headers={"Authorization": token.token}
            )
        except httpx.HTTPError as e:
            logger.warning(f"Userinfo unreachable: {type(e).__name__}")
            raise _identity_provider_unavailable() from None
        if response.status_code in (
            status.HTTP_400_BAD_REQUEST,
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_403_FORBIDDEN,
        ):
            logger.warning(
                f"Userinfo rejected the access token: {response.status_code}"
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Userinfo rejected the access token",
            )
        if not response.is_success:
            logger.warning(f"Userinfo failed with status {response.status_code}")
            raise _identity_provider_unavailable()
        try:
            body = response.json()
        except ValueError:
            logger.warning(
                "Userinfo answered with a body that is not JSON: "
                f"{response.headers.get('content-type')}"
            )
            raise _identity_provider_unavailable() from None
        try:
            return OIDCIdentity.model_validate(body), body
        except ValueError as e:
            logger.warning(f"Userinfo returned no usable identity: {type(e).__name__}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Userinfo returned no usable identity",
            ) from None

    def _identity_from_claims(token: JWTToken) -> OIDCIdentity:
        try:
            return OIDCIdentity.from_claims(
                token.claims, token.sub, settings.OIDC_EMAIL_CLAIM
            )
        except ValueError as e:
            logger.warning(f"Access token lacks identity claims: {type(e).__name__}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Access token lacks identity claims",
            ) from None

    def _identity_provider_unavailable() -> HTTPException:
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Identity provider unavailable",
        )

    def api_key_authenticated(
        api_key: Annotated[bool, Depends(secured_api_key)],
        jwt_token: Annotated[str, Depends(unvalidated_token)],
    ) -> JWTToken:
        if not api_key and not jwt_token:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Unauthenticated"
            )
        if not api_key:
            return secured_call(jwt_token)
        else:
            return JWTToken(sub=SYSTEM_ACCOUNT_BOT_EXTERNAL_ID, token="")

    def get_authenticated_user(
        token: Annotated[JWTToken, Depends(api_key_authenticated)],
        db: SystemDbSession,
    ) -> UserModel:
        result = db.scalars(
            select(UserModel).where(UserModel.external_id == token.sub)
        ).one_or_none()
        if not result:
            return authorize_user(token, db)
        return ensure_active(result)

    def get_authenticated_identity(
        request: Request,
        api_key: Annotated[bool, Depends(secured_api_key)],
        jwt_token: Annotated[str, Depends(unvalidated_token)],
        db: SystemDbSession,
        machine_key: MachineKey = None,
    ) -> Identity:
        if machine_key:
            return _authenticate_machine_user(request, machine_key, db)
        return get_authenticated_user(api_key_authenticated(api_key, jwt_token), db)

else:

    def unvalidated_token(token: str = "") -> str:
        return token

    def user(
        user: Annotated[
            Optional[str], Header(alias="X-User", include_in_schema=False)
        ] = None,
    ) -> str:
        if user:
            return user
        return settings.DEFAULT_USERNAME

    # The token dependency is replaced by the user we want to use in this mode
    def secured_call(
        token: Annotated[str, Depends(user)],
    ) -> JWTToken:
        return generate_default_jwt_token(user=token)

    def generate_default_jwt_token(
        user: str,
    ) -> JWTToken:
        return JWTToken(sub=user, token="")

    def authorize_user(
        token: Annotated[JWTToken, Depends(secured_call)],
        db: SystemDbSession,
    ) -> UserModel:
        if "@" not in token.sub:
            raise Exception("Default username must be an email address")
        given_name, _, family_name = token.sub.split("@")[0].partition(".")
        oidc_user = OIDCIdentity(
            sub=token.sub,
            name=f"{given_name} {family_name}".strip(),
            given_name=given_name,
            family_name=family_name,
            email=token.sub,
            username=token.sub,
        )
        return _sign_in(token, oidc_user, IdentitySource.NO_OIDC, {}, db)

    def get_authenticated_user(
        token: Annotated[JWTToken, Depends(secured_call)],
        db: SystemDbSession,
    ) -> UserModel:
        user: Optional[UserModel] = db.scalars(
            select(UserModel).where(UserModel.external_id == token.sub)
        ).one_or_none()
        if not user:
            return authorize_user(token, db)
        return ensure_active(user)

    def api_key_authenticated(
        api_key: Annotated[bool, Depends(secured_api_key)],
        jwt_token: Annotated[str, Depends(unvalidated_token)],
    ) -> JWTToken:
        return secured_call(jwt_token)

    def get_authenticated_identity(  # type: ignore[misc]
        request: Request,
        token: Annotated[JWTToken, Depends(secured_call)],
        db: SystemDbSession,
        machine_key: MachineKey = None,
    ) -> Identity:
        if machine_key:
            return _authenticate_machine_user(request, machine_key, db)
        return get_authenticated_user(token, db)


AuthenticatedUser = Annotated[UserModel, Depends(get_authenticated_user)]
AuthenticatedIdentity = Annotated[Identity, Depends(get_authenticated_identity)]


def _authenticate_machine_user(
    request: Request, machine_key: str, db: Session
) -> Identity:
    from app.core.authz.authorization import Enforcement

    machine_user = find_machine_user_by_token_hash(db, hash_token(machine_key))
    if machine_user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked machine user token",
        )
    route = request.scope["route"]
    if not any(isinstance(d.call, Enforcement) for d in route.dependant.dependencies):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Machine user tokens can't access this endpoint",
        )
    return machine_user


def _sign_in(
    token: JWTToken,
    identity: OIDCIdentity,
    source: IdentitySource,
    claims: dict,
    db: Session,
) -> UserModel:
    try:
        db_user = SignInService(db).sign_in(token.sub, identity, source, claims)
    except SignInRefusedError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e)
        ) from None
    except UserDeactivatedError:
        raise USER_DEACTIVATED_ERROR from None
    db.commit()

    return db_user
